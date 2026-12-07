"""Make a password hash for the app's secrets.

Usage:  python tools/make_password_hash.py
Type the new password twice. Copy the line it prints into the Secrets,
as that person's  password_hash = "..."
"""
import getpass

import bcrypt

while True:
    p1 = getpass.getpass("New password: ")
    if len(p1) < 6:
        print("Use at least 6 characters.")
        continue
    p2 = getpass.getpass("Type it again: ")
    if p1 != p2:
        print("They don't match. Try again.")
        continue
    break
h = bcrypt.hashpw(p1.encode(), bcrypt.gensalt()).decode()
print("\nCopy this line into the Secrets for that person:\n")
print(f'password_hash = "{h}"\n')
