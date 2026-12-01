import asyncio
import sqlite3
from backend.app.core.security import get_password_hash

def setup_superadmin():
    conn = sqlite3.connect('callmate.db')
    cursor = conn.cursor()

    email = 'abhishekpatrot30@gmail.com'
    pwd_hash = get_password_hash('Abhi@1234')

    cursor.execute('SELECT id FROM users WHERE email = ?', (email,))
    row = cursor.fetchone()
    if row:
        cursor.execute('''
            UPDATE users 
            SET hashed_password = ?, role = 'SUPERADMIN', status = 'ACTIVE', is_verified = 1, full_name = 'Abhishek Patrot'
            WHERE email = ?
        ''', (pwd_hash, email))
        print(f"Updated {email} to SUPERADMIN and ACTIVE")
    else:
        cursor.execute('''
            INSERT INTO users (email, hashed_password, full_name, role, status, is_verified, preferred_language, timezone, notification_preferences, created_at, updated_at)
            VALUES (?, ?, 'Abhishek Patrot', 'SUPERADMIN', 'ACTIVE', 1, 'en', 'Asia/Kolkata', '{}', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        ''', (email, pwd_hash))
        print(f"Inserted {email} as SUPERADMIN")

    # Demote any other user from SUPERADMIN to USER
    cursor.execute("UPDATE users SET role = 'USER' WHERE email != ? AND role = 'SUPERADMIN'", (email,))
    conn.commit()

    print("Current users in callmate.db:")
    for r in cursor.execute('SELECT id, email, role, status FROM users').fetchall():
        print("  -", r)
    conn.close()

if __name__ == '__main__':
    setup_superadmin()
