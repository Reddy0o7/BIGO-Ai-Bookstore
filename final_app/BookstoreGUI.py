"""
BookstoreGUI.py  (pseudocode 4.1 BookstoreGUI)

This is the main file of the Big O Smart Bookstore. Run it, then open http://localhost:5050

What it does:
  1. Starts a small web server (Flask).
  2. Sends the page (templates/BookstoreGUI.html + static/BookstoreGUI.js) to the browser.
  3. Every time the user clicks something, the browser asks one of the "/api/..." addresses
     below. Each one calls the right class from the bookstore folder and sends back the answer.

So this file doesn't do any bookstore rules itself. It just connects the screens to the classes.
"""
import base64
import os
import secrets

from flask import Flask, jsonify, render_template, request, session

from bookstore import (AccountManager, AuthManager, Catalog_and_Book, DataStore,
                       RatingManager_and_TabooFilter, Recommender, User_and_Subclasses)
from bookstore.ChatBot_RAGEngine_OllamaLLM import ChatBot, OllamaLLM
from bookstore.FaceRecognizer_VoiceRecognizer_EmotionDetector import FaceRecognizer, VoiceRecognizer
from bookstore.RatingManager_and_TabooFilter import TabooFilter
from bookstore.trace import get_trace, trace
