"""FaceRecognizer, EmotionDetector and VoiceRecognizer.

Face: the browser runs the face models (face detection -> 68 landmarks -> 128-number face
"fingerprint" + expression scores) on the webcam picture. The server keeps each user's
fingerprints from registration and finds the closest one at login.

Voice: the browser records a short WAV clip. The server turns it into MFCC features
(the standard features for speaker recognition, from the python_speech_features library)
and a nearest-centroid classifier picks the registered user it sounds most like.
"""
import glob
import io
import json
import os
import wave

import numpy as np
from python_speech_features import mfcc

from . import DataStore
from .trace import trace

FACE_DIR = DataStore.path("faces")
VOICE_DIR = DataStore.path("voices")

FACE_MAX_DISTANCE = 0.50   # smaller = stricter face match (0.6 is the usual limit)
VOICE_MAX_DISTANCE = 1.30  # smaller = stricter voice match
VOICE_SCALE = np.array([5.0] * 13 + [2.5] * 13)  # normal amount each voice feature changes
EMOTION_MIN_CONF = 0.30    # strongest mood must be at least this, else "neutral" (no change)


# ---------------------------------------------------------------- face
class FaceRecognizer:
    @staticmethod
    def _file(userID):
        return os.path.join(FACE_DIR, f"{userID}.json")

    @staticmethod
    def train(userID, descriptors):
        """Saves the user's face fingerprints (this is their 'training data')."""
        trace("FaceRecognizer.train")
        good = [d for d in descriptors if isinstance(d, list) and len(d) == 128]
        if not good:
            return False
        os.makedirs(FACE_DIR, exist_ok=True)
        with open(FaceRecognizer._file(userID), "w") as fh:
            json.dump(good, fh)
        return True

    @staticmethod
    def enrolled(userID):
        return os.path.exists(FaceRecognizer._file(userID))

    @staticmethod
    def identify(descriptor):
        """Returns (userID, distance, confidence). userID is None if nobody is close enough."""
        trace("FaceRecognizer.identify")
        q = np.asarray(descriptor, dtype=np.float32)
        if q.shape != (128,):
            return None, 9.0, 0.0
        best, best_d = None, 9.0
        for f in glob.glob(os.path.join(FACE_DIR, "*.json")):
            userID = os.path.splitext(os.path.basename(f))[0]
            with open(f) as fh:
                samples = np.asarray(json.load(fh), dtype=np.float32)
            d = float(np.min(np.linalg.norm(samples - q, axis=1)))
            if d < best_d:
                best, best_d = userID, d
        conf = max(0.0, 1.0 - best_d / 0.8)
        if best_d > FACE_MAX_DISTANCE:
            return None, best_d, conf
        return best, best_d, conf

    @staticmethod
    def same_face_as_someone(descriptors, except_user=None):
        """Used at registration so one person can't register twice."""
        for d in descriptors:
            uid, dist, _ = FaceRecognizer.identify(d)
            if uid and uid != except_user and dist < 0.42:
                return uid
        return None


class EmotionDetector:
    # the face model gives 7 scores; we fold them into the 5 moods from our design
    FOLD = {"happy": "happy", "sad": "sad", "angry": "angry", "surprised": "surprised",
            "neutral": "neutral", "fearful": "sad", "disgusted": "angry"}

    @staticmethod
    def detectEmotion(expressions):
        trace("EmotionDetector.detectEmotion")
        if not isinstance(expressions, dict) or not expressions:
            return "neutral", 0.0
        scores = {}
        for k, v in expressions.items():
            mood = EmotionDetector.FOLD.get(k)
            if mood:
                scores[mood] = scores.get(mood, 0) + float(v)
        # "neutral" is almost always the biggest score, so we skip it and take the
        # strongest real mood. A frown only scores about 0.3-0.5 "sad", so the bar is 0.30.
        scores.pop("neutral", None)
        label = max(scores, key=scores.get)
        conf = scores[label]
        if conf < EMOTION_MIN_CONF:
            return "neutral", conf
        return label, conf


# ---------------------------------------------------------------- voice
def read_wav(data):
    """Turns the WAV bytes from the browser into a list of numbers (the sound wave)."""
    with wave.open(io.BytesIO(data)) as w:
        rate = w.getframerate()
        samples = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return samples, rate


class VoiceRecognizer:
    @staticmethod
    def extractFeatures(wav_bytes):
        """Pseudocode: trim silence, compute MFCC, average over time."""
        trace("VoiceRecognizer.extractFeatures")
        try:
            samples, rate = read_wav(wav_bytes)
        except Exception:
            return None
        # MFCC = 13 numbers per 10 ms that describe how the voice sounds.
        # Column 0 is the loudness of each slice; we use it to drop the silent parts.
        m = mfcc(samples, rate, numcep=14, nfft=1024)
        loud = m[:, 0] > m[:, 0].max() - 4
        m = m[loud, 1:]
        if len(m) < 20:              # less than 0.2 s of speech
            return None
        # average (and spread) of each MFCC number over the whole clip
        return np.concatenate([m.mean(axis=0), m.std(axis=0)]).tolist()

    @staticmethod
    def enrolled(userID):
        return os.path.exists(os.path.join(VOICE_DIR, f"{userID}.json"))

    @staticmethod
    def train(userID, clips):
        """Saves the clips and their features. The 'model' is just every user's saved features."""
        trace("VoiceRecognizer.train")
        folder = os.path.join(VOICE_DIR, userID)
        os.makedirs(folder, exist_ok=True)
        features = []
        for i, clip in enumerate(clips):
            f = VoiceRecognizer.extractFeatures(clip)
            if f is not None:
                features.append(f)
                with open(os.path.join(folder, f"clip{i + 1}.wav"), "wb") as fh:
                    fh.write(clip)
        if len(features) < 2:
            return False
        with open(os.path.join(VOICE_DIR, f"{userID}.json"), "w") as fh:
            json.dump(features, fh)
        return True

    @staticmethod
    def identify(wav_bytes):
        """Nearest-centroid classifier: compare the clip to each user's average voice.
        Returns (userID or None, distance, confidence, reason)."""
        trace("VoiceRecognizer.identify")
        f = VoiceRecognizer.extractFeatures(wav_bytes)
        if f is None:
            return None, 9.0, 0.0, "No speech heard, please speak a bit louder"
        f = np.array(f)
        distances = {}
        for file in glob.glob(os.path.join(VOICE_DIR, "*.json")):
            userID = os.path.splitext(os.path.basename(file))[0]
            with open(file) as fh:
                average_voice = np.array(json.load(fh)).mean(axis=0)
            # divide by VOICE_SCALE so every MFCC number counts about the same
            distances[userID] = float(np.sqrt(np.mean(((f - average_voice) / VOICE_SCALE) ** 2)))
        if not distances:
            return None, 9.0, 0.0, "Nobody has registered a voice yet"
        print("[voice] distances:", {k: round(v, 2) for k, v in distances.items()})
        ranked = sorted(distances, key=distances.get)
        best = ranked[0]
        d = distances[best]
        conf = max(0.0, 1.0 - d / (2 * VOICE_MAX_DISTANCE))
        if d > VOICE_MAX_DISTANCE:
            return None, d, conf, "Voice not recognised, please try again"
        if len(ranked) > 1 and distances[ranked[1]] - d < 0.15:
            return None, d, conf, "Voice too close to more than one user, please try again"
        return best, d, conf, ""

