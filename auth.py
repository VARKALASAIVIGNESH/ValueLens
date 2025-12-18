import os
from datetime import datetime
from functools import wraps
from flask import session, redirect, url_for
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

# MongoDB connection
MONGODB_URI = os.getenv("MONGODB_URI")
client = MongoClient(MONGODB_URI)
db = client['dataset_analyzer']  # Database name
users_collection = db['users']  # Collection name
dashboards_collection = db['dashboards']  # Dashboard collection
activity_collection = db['user_activity']  # Activity collection

def init_users_db():
    """Initialize MongoDB connection and create indexes"""
    try:
        # Create unique index on username and email
        users_collection.create_index("username", unique=True)
        users_collection.create_index("email", unique=True)
        print("✅ MongoDB connected successfully")
    except Exception as e:
        print(f"⚠️ MongoDB connection warning: {e}")

def create_user(username, email, password):
    """Create a new user in MongoDB"""
    try:
        # Check if user already exists
        if users_collection.find_one({"$or": [{"username": username}, {"email": email}]}):
            return False, "Username or email already exists"
        
        # Create user directory structure
        user_dir = os.path.join('user_data', username)
        os.makedirs(os.path.join(user_dir, 'uploads'), exist_ok=True)
        os.makedirs(os.path.join(user_dir, 'processed'), exist_ok=True)
        os.makedirs(os.path.join(user_dir, 'dashboards'), exist_ok=True)
        
        # Generate OTP
        from email_service import generate_otp, send_otp_email
        otp_code = generate_otp()
        
        # Create new user document (pending verification)
        new_user = {
            "username": username,
            "email": email,
            "password": password,
            "email_verified": False,
            "otp_code": otp_code,
            "otp_expiry": datetime.now(),
            "created_at": datetime.now(),
            "last_login": None
        }
        
        users_collection.insert_one(new_user)
        
        # Send OTP email
        success, message = send_otp_email(email, otp_code, username)
        
        if success:
            return True, "User created. Please check your email for OTP."
        else:
            return True, f"User created. {message}"
    
    except Exception as e:
        return False, f"Error creating user: {str(e)}"

def authenticate_user(username, password):
    """Authenticate user credentials"""
    try:
        user = users_collection.find_one({"username": username})
        
        if user and user['password'] == password:
            # Check email verification
            if not user.get('email_verified', False):
                return False, None  # Email not verified yet
            
            # Update last login
            users_collection.update_one(
                {"username": username},
                {"$set": {"last_login": datetime.now()}}
            )
            return True, user
        
        return False, None
    
    except Exception as e:
        print(f"Authentication error: {e}")
        return False, None

def get_user(username):
    """Get user by username"""
    try:
        user = users_collection.find_one({"username": username})
        return user
    except Exception as e:
        print(f"Error fetching user: {e}")
        return None

def verify_otp(username, otp_code):
    """Verify OTP code"""
    try:
        user = users_collection.find_one({"username": username})
        
        if not user:
            return False, "User not found"
        
        if user.get('email_verified'):
            return False, "Email already verified"
        
        # Check OTP expiry (1 minute)
        from datetime import timedelta
        expiry_time = user.get('otp_expiry') + timedelta(minutes=1)
        
        if datetime.now() > expiry_time:
            return False, "OTP expired. Please request a new one."
        
        if user.get('otp_code') == otp_code:
            # Mark as verified
            users_collection.update_one(
                {"username": username},
                {"$set": {"email_verified": True}, "$unset": {"otp_code": "", "otp_expiry": ""}}
            )
            return True, "Email verified successfully!"
        else:
            return False, "Invalid OTP code"
    
    except Exception as e:
        print(f"OTP verification error: {e}")
        return False, f"Verification failed: {str(e)}"

def resend_otp(username):
    """Resend OTP to user"""
    try:
        user = users_collection.find_one({"username": username})
        
        if not user:
            return False, "User not found"
        
        if user.get('email_verified'):
            return False, "Email already verified"
        
        # Check if 60 seconds passed
        from datetime import timedelta
        last_sent = user.get('otp_expiry')
        if last_sent and datetime.now() < last_sent + timedelta(seconds=60):
            remaining = 60 - (datetime.now() - last_sent).seconds
            return False, f"Please wait {remaining} seconds before resending"
        
        # Generate new OTP
        from email_service import generate_otp, send_otp_email
        otp_code = generate_otp()
        
        # Update OTP
        users_collection.update_one(
            {"username": username},
            {"$set": {"otp_code": otp_code, "otp_expiry": datetime.now()}}
        )
        
        # Send email
        success, message = send_otp_email(user['email'], otp_code, username)
        return success, message
    
    except Exception as e:
        print(f"Resend OTP error: {e}")
        return False, f"Failed to resend: {str(e)}"

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def get_user_dir(username):
    """Get user's data directory"""
    return os.path.join('user_data', username)


# Dashboard Management Functions
import secrets

def save_dashboard(username, dashboard_name, charts):
    """Save dashboard to MongoDB"""
    try:
        # Limit to 4 charts
        if len(charts) > 4:
            return False, "Maximum 4 charts allowed per dashboard"
        
        # Generate share token
        share_token = secrets.token_urlsafe(16)
        
        dashboard = {
            "user_id": username,
            "dashboard_name": dashboard_name,
            "charts": charts,
            "share_token": share_token,
            "is_public": False,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }
        
        result = dashboards_collection.insert_one(dashboard)
        return True, {"dashboard_id": str(result.inserted_id), "share_token": share_token}
    
    except Exception as e:
        return False, f"Error saving dashboard: {str(e)}"


def get_user_dashboards(username):
    """Get all dashboards for a user"""
    try:
        dashboards = list(dashboards_collection.find({"user_id": username}).sort("updated_at", -1))
        for dashboard in dashboards:
            dashboard['_id'] = str(dashboard['_id'])
        return dashboards
    except Exception as e:
        print(f"Error fetching dashboards: {e}")
        return []


def get_dashboard_by_token(share_token):
    """Get dashboard by share token (for public view)"""
    try:
        dashboard = dashboards_collection.find_one({"share_token": share_token})
        if dashboard:
            dashboard['_id'] = str(dashboard['_id'])
        return dashboard
    except Exception as e:
        print(f"Error fetching dashboard: {e}")
        return None


def update_dashboard_public_status(dashboard_id, is_public):
    """Toggle dashboard public/private"""
    try:
        from bson import ObjectId
        dashboards_collection.update_one(
            {"_id": ObjectId(dashboard_id)},
            {"$set": {"is_public": is_public, "updated_at": datetime.now()}}
        )
        return True
    except Exception as e:
        print(f"Error updating dashboard: {e}")
        return False


def delete_dashboard(dashboard_id, username):
    """Delete dashboard (only owner can delete)"""
    try:
        from bson import ObjectId
        result = dashboards_collection.delete_one({
            "_id": ObjectId(dashboard_id),
            "user_id": username
        })
        return result.deleted_count > 0
    except Exception as e:
        print(f"Error deleting dashboard: {e}")
        return False


# User Activity Tracking
def log_upload(username, filename, rows, columns):
    """Log file upload activity"""
    try:
        activity_collection.update_one(
            {"user_id": username},
            {
                "$push": {
                    "uploads": {
                        "filename": filename,
                        "rows": rows,
                        "columns": columns,
                        "date": datetime.now()
                    }
                },
                "$setOnInsert": {"user_id": username}
            },
            upsert=True
        )
    except Exception as e:
        print(f"Error logging upload: {e}")


def log_query(username, question, answer):
    """Log AI query"""
    try:
        activity_collection.update_one(
            {"user_id": username},
            {
                "$push": {
                    "queries": {
                        "$each": [{
                            "question": question,
                            "answer": answer[:200],  # Store first 200 chars
                            "date": datetime.now()
                        }],
                        "$slice": -50  # Keep only last 50 queries
                    }
                },
                "$setOnInsert": {"user_id": username}
            },
            upsert=True
        )
    except Exception as e:
        print(f"Error logging query: {e}")


def get_user_activity(username):
    """Get user activity history"""
    try:
        activity = activity_collection.find_one({"user_id": username})
        if not activity:
            return {"uploads": [], "queries": []}
        
        # Return recent activity
        return {
            "uploads": activity.get("uploads", [])[-10:],  # Last 10 uploads
            "queries": activity.get("queries", [])[-10:]   # Last 10 queries
        }
    except Exception as e:
        print(f"Error fetching activity: {e}")
        return {"uploads": [], "queries": []}


def get_user_stats(username):
    """Get user statistics"""
    try:
        activity = activity_collection.find_one({"user_id": username})
        dashboard_count = dashboards_collection.count_documents({"user_id": username})
        
        stats = {
            "total_uploads": len(activity.get("uploads", [])) if activity else 0,
            "total_queries": len(activity.get("queries", [])) if activity else 0,
            "total_dashboards": dashboard_count
        }
        return stats
    except Exception as e:
        print(f"Error fetching stats: {e}")
        return {"total_uploads": 0, "total_queries": 0, "total_dashboards": 0}


# Initialize on import
init_users_db()
