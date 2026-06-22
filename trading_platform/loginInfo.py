"""
Login credentials loader. DO NOT modify this structure.
All other modules import credentials from here.
"""

from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("API_KEY")
Secret_Key = os.getenv("SECRET_KEY")
CLIENT_ID = os.getenv("CLIENT_ID")
PIN = os.getenv("PIN")
TOTP_SECRET = os.getenv("TOTP_SECRET")

appPass = os.getenv("APP_PASS")
