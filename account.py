import base64
import hashlib
import hmac
import json
import os
from pathlib import Path

ROUNDS = 200000

MIN_PASSWORD = 4

ACCOUNT_FILE = Path(__file__).with_name("accounts.json")

CODE_START = "CAT1:"


class AccountError(Exception):
    pass


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ROUNDS).hex()


def make_code(cats):
    text = json.dumps({str(number): cats[number] for number in sorted(cats)}, separators=(",", ":"))
    return CODE_START + base64.b64encode(text.encode()).decode()


def read_code(code, all_cats):
    code = "".join(code.split())
    if not code.startswith(CODE_START):
        raise AccountError("這不是貓咪清單的代碼")
    try:
        data = json.loads(base64.b64decode(code[len(CODE_START):], validate=True))
        return check_cats(data, all_cats)
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        raise AccountError("代碼不完整，請重新複製一次") from None


def check_cats(data, all_cats):
    result = {}
    for key, (form, level) in data.items():
        number = int(key)
        if not 0 <= number < len(all_cats) or type(form) is not int or type(level) is not int:
            raise ValueError(key)
        cat = all_cats[number]
        result[number] = [
            max(1, min(form, len(cat["forms"]))),
            max(1, min(level, cat["max_level"])),
        ]
    return result


class Accounts:
    def __init__(self, all_cats, path=None):
        self.all_cats = all_cats
        self.path = Path(path or ACCOUNT_FILE)
        self.name = None
        self.cats = {}

    def read(self):
        try:
            users = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise AccountError("帳號檔案 accounts.json 壞掉了") from None
        return users

    def write(self, users):
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(users, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.path)

    def register(self, name, password):
        name = name.strip()
        users = self.read()
        if not name:
            raise AccountError("請輸入名字")
        if len(name) > 20:
            raise AccountError("名字最多 20 個字")
        if name in users:
            raise AccountError("這個名字已經有人用了")
        if len(password) < MIN_PASSWORD:
            raise AccountError(f"密碼至少要 {MIN_PASSWORD} 個字")
        salt = os.urandom(16).hex()
        users[name] = {"salt": salt, "hash": hash_password(password, salt), "cats": {}}
        self.write(users)
        self.name, self.cats = name, {}

    def login(self, name, password):
        name = name.strip()
        user = self.read().get(name)
        if not user or not hmac.compare_digest(hash_password(password, user["salt"]), user["hash"]):
            raise AccountError("名字或密碼不對")
        try:
            cats = check_cats(user["cats"], self.all_cats)
        except (ValueError, TypeError, AttributeError):
            raise AccountError("帳號檔案 accounts.json 壞掉了") from None
        self.name, self.cats = name, cats

    def logout(self):
        self.name, self.cats = None, {}

    def set_cat(self, cat_id, form, level):
        if form:
            self.cats.update(check_cats({cat_id: (form, level)}, self.all_cats))
        else:
            self.cats.pop(cat_id, None)
        self.save()

    def save(self):
        users = self.read()
        users[self.name]["cats"] = self.cats
        self.write(users)

    def delete(self):
        users = self.read()
        users.pop(self.name, None)
        self.write(users)
        self.logout()
