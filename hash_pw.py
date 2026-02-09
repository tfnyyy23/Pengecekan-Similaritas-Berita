import bcrypt

pw = "admin123"
hash_pw = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()
print(hash_pw)
