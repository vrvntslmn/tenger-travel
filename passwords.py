# Нууц үгийг шифрлэх (hash) ба шалгах.
# scrypt арга: нууц үгийг буцааж тайлах боломжгүй, зөвхөн "таарч байна уу" гэдгийг шалгана.

import hashlib
import hmac
import os

N, R, P = 2 ** 14, 8, 1


def hash_password(password):
    salt = os.urandom(16)  # Нууц үг бүрт санамсаргүй "давс" нэмнэ
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=32)
    return f"scrypt${N}${R}${P}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        method, *parameters, salt, digest = stored.split("$")
        if method == "scrypt":
            n, r, p = map(int, parameters)
            salt_bytes = bytes.fromhex(salt)
            digest_size, max_memory = 32, 0
        elif method.startswith("scrypt:") and not parameters:
            # Werkzeug-ийн scrypt форматад давс нь hex бус, энгийн текст байдаг.
            n, r, p = map(int, method.split(":")[1:])
            salt_bytes = salt.encode("utf-8")
            digest_size, max_memory = 64, 64 * 1024 * 1024
        else:
            return False

        check = hashlib.scrypt(password.encode("utf-8"), salt=salt_bytes, n=n, r=r,
                               p=p, dklen=digest_size, maxmem=max_memory)
        return hmac.compare_digest(check.hex(), digest)
    except (ValueError, AttributeError, TypeError, OverflowError):
        return False


# Нэвтрэх нэр олдоогүй үед ч ижил хугацаа зарцуулахад хэрэглэнэ
DUMMY_HASH = hash_password("dummy-password-for-timing")
