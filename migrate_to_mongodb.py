"""
Migration script to transfer users from JSON to MongoDB
"""
import json
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

# MongoDB connection
MONGODB_URI = os.getenv("MONGODB_URI")
client = MongoClient(MONGODB_URI)
db = client['dataset_analyzer']
users_collection = db['users']

def migrate_users_to_mongodb():
    """Migrate users from users.json to MongoDB"""
    
    # Check if users.json exists
    if not os.path.exists('users.json'):
        print("❌ users.json not found. No migration needed.")
        return
    
    try:
        # Load existing users from JSON
        with open('users.json', 'r') as f:
            data = json.load(f)
        
        users = data.get('users', [])
        
        if not users:
            print("ℹ️ No users found in users.json")
            return
        
        print(f"📋 Found {len(users)} user(s) in users.json")
        
        # Migrate each user
        migrated = 0
        skipped = 0
        
        for user in users:
            try:
                # Check if user already exists in MongoDB
                existing = users_collection.find_one({"username": user['username']})
                
                if existing:
                    print(f"⏭️ Skipping {user['username']} - already exists in MongoDB")
                    skipped += 1
                    continue
                
                # Insert user into MongoDB
                users_collection.insert_one(user)
                print(f"✅ Migrated user: {user['username']}")
                migrated += 1
                
            except Exception as e:
                print(f"❌ Error migrating {user.get('username', 'unknown')}: {e}")
        
        print(f"\n🎉 Migration complete!")
        print(f"  ✅ Migrated: {migrated} user(s)")
        print(f"  ⏭️ Skipped: {skipped} user(s)")
        
        # Optionally backup the JSON file
        backup_path = 'users.json.backup'
        if migrated > 0:
            os.rename('users.json', backup_path)
            print(f"💾 Original users.json backed up to: {backup_path}")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")

if __name__ == "__main__":
    print("🚀 Starting user migration from JSON to MongoDB...\n")
    migrate_users_to_mongodb()
