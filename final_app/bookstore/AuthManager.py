"""AuthManager: registration and face / voice login."""
import re

from . import User_and_Subclasses
from .FaceRecognizer_VoiceRecognizer_EmotionDetector import EmotionDetector, FaceRecognizer, VoiceRecognizer
from .trace import trace


def registerUser(username, name, face_descriptors, voice_clips, as_super_user=False):
    """Returns (user, error)."""
    trace("AuthManager.registerUser")
    username = (username or "").strip().lower()
    name = (name or "").strip() or username.title()
    if not re.fullmatch(r"[a-z0-9_]{3,20}", username):
        return None, "Username must be 3-20 letters, numbers or _"
    existing = User_and_Subclasses.get_user(username)
    setting_up_su = as_super_user and existing and existing.userType == "SU" and not (
        FaceRecognizer.enrolled(username) or VoiceRecognizer.enrolled(username))
    if existing and not setting_up_su:
        return None, "Please choose another username"
    if as_super_user and not setting_up_su:
        return None, "Super-user setup is only for the existing super-user account before it has a face or voice"
    if not face_descriptors and not voice_clips:
        return None, "Please record face or voice samples"
    if face_descriptors:
        if len(face_descriptors) < 2:
            return None, "Samples not clear, please take at least 2 face pictures"
        other = FaceRecognizer.same_face_as_someone(face_descriptors, except_user=username)
        if other:
            return None, f"This face is already registered (as {other})"
    if voice_clips and len(voice_clips) < 2:
        return None, "Please record at least 2 voice clips"
    if face_descriptors and not FaceRecognizer.train(username, face_descriptors):
        return None, "Face samples not clear, please record again"
    if voice_clips and not VoiceRecognizer.train(username, voice_clips):
        return None, "Voice samples not clear (we could not hear speech), please record again"
    if setting_up_su:
        return existing, ""
    user = User_and_Subclasses.RegisteredCustomer({"userID": username, "name": name})
    User_and_Subclasses.save_user(user)
    return user, ""


def loginByFace(descriptor, expressions):
    """Step 1 of face login. Returns (candidate user, emotion, confidence, error)."""
    trace("AuthManager.loginByFace")
    userID, dist, conf = FaceRecognizer.identify(descriptor)
    print(f"[face] best={userID} distance={dist:.3f}")
    if not userID:
        return None, None, conf, "Login failed, face not recognised. Please try again"
    user = User_and_Subclasses.get_user(userID)
    if not user:
        return None, None, conf, "Login failed, please try again"
    emotion, _ = EmotionDetector.detectEmotion(expressions)   # the picture itself is never saved
    return user, emotion, conf, ""


def loginByVoice(clip):
    trace("AuthManager.loginByVoice")
    userID, dist, conf, reason = VoiceRecognizer.identify(clip)
    if not userID:
        return None, conf, reason
    user = User_and_Subclasses.get_user(userID)
    if not user:
        return None, conf, "Login failed, please try again"
    return user, conf, ""


def confirmLogin(userID):
    """Step 2: the user said 'Yes, this is me'. Suspended accounts stop here."""
    trace("AuthManager.confirmLogin")
    user = User_and_Subclasses.get_user(userID)
    if not user:
        return None, "Login failed"
    if user.status == "suspended":
        return None, "Account suspended. Please contact the super-user to reopen it."
    return user, ""
