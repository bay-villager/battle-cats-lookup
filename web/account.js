const ROUNDS = 200000;
const MIN_PASSWORD = 4;
const CODE_START = "CAT1:";
const KEY = "battle-cats-accounts";
const NOW = "battle-cats-now";

export class AccountError extends Error {}

const toHex = bytes => [...bytes].map(byte => byte.toString(16).padStart(2, "0")).join("");
const fromHex = text => Uint8Array.from(text.match(/../g), pair => parseInt(pair, 16));

export async function hashPassword(password, salt) {
  if (!globalThis.crypto?.subtle) throw new AccountError("要用 https 開頭的網址才能登入");
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    {name: "PBKDF2", hash: "SHA-256", salt: fromHex(salt), iterations: ROUNDS}, key, 256);
  return toHex(new Uint8Array(bits));
}

export function makeCode(cats) {
  return CODE_START + btoa(JSON.stringify(cats));
}

export function checkCats(data, allCats) {
  if (data === null || typeof data !== "object" || Array.isArray(data)) throw new AccountError("代碼不完整，請重新複製一次");
  const result = {};
  for (const [key, value] of Object.entries(data)) {
    const cat = /^\d+$/.test(key) ? allCats[Number(key)] : undefined;
    if (!cat || !Array.isArray(value) || value.length !== 2 || !value.every(Number.isInteger)) {
      throw new AccountError("代碼不完整，請重新複製一次");
    }
    const [form, level] = value;
    result[Number(key)] = [
      Math.max(1, Math.min(form, cat.forms.length)),
      Math.max(1, Math.min(level, cat.max_level)),
    ];
  }
  return result;
}

export function readCode(code, allCats) {
  code = code.replace(/\s+/g, "");
  if (!code.startsWith(CODE_START)) throw new AccountError("這不是貓咪清單的代碼");
  let data;
  try {
    data = JSON.parse(atob(code.slice(CODE_START.length)));
  } catch {
    throw new AccountError("代碼不完整，請重新複製一次");
  }
  return checkCats(data, allCats);
}

export class Accounts {
  constructor(allCats, storage, session = null) {
    this.allCats = allCats;
    this.storage = storage;
    this.session = session;
    this.name = null;
    this.cats = {};
  }

  enter(name, cats) {
    this.name = name;
    this.cats = cats;
    try {
      if (name === null) this.session?.removeItem(NOW);
      else this.session?.setItem(NOW, name);
    } catch {
    }
  }

  resume() {
    try {
      const name = this.session?.getItem(NOW) ?? null;
      const user = this.read().get(name);
      if (user) this.enter(name, checkCats(user.cats, this.allCats));
    } catch {
      this.enter(null, {});
    }
  }

  read() {
    try {
      return new Map(JSON.parse(this.storage.getItem(KEY) ?? "[]"));
    } catch {
      throw new AccountError("這個瀏覽器裡的帳號資料壞掉了，或是不能存檔");
    }
  }

  write(users) {
    try {
      this.storage.setItem(KEY, JSON.stringify([...users]));
    } catch {
      throw new AccountError("瀏覽器不讓網站存檔（可能是無痕模式）");
    }
  }

  async register(name, password) {
    name = name.trim();
    if (!name) throw new AccountError("請輸入名字");
    if ([...name].length > 20) throw new AccountError("名字最多 20 個字");
    if (this.read().has(name)) throw new AccountError("這個名字已經有人用了");
    if ([...password].length < MIN_PASSWORD) throw new AccountError(`密碼至少要 ${MIN_PASSWORD} 個字`);
    const salt = toHex(crypto.getRandomValues(new Uint8Array(16)));
    const hash = await hashPassword(password, salt);
    const users = this.read();
    if (users.has(name)) throw new AccountError("這個名字已經有人用了");
    users.set(name, {salt, hash, cats: {}});
    this.write(users);
    this.enter(name, {});
  }

  async login(name, password) {
    name = name.trim();
    const user = this.read().get(name);
    if (!user || await hashPassword(password, user.salt) !== user.hash) throw new AccountError("名字或密碼不對");
    this.enter(name, checkCats(user.cats, this.allCats));
  }

  logout() {
    this.enter(null, {});
  }

  setCat(catId, form, level) {
    if (form) Object.assign(this.cats, checkCats({[catId]: [form, level]}, this.allCats));
    else delete this.cats[catId];
    this.save();
  }

  save() {
    const users = this.read();
    const user = users.get(this.name);
    if (!user) throw new AccountError("這個帳號已經被刪掉了，請重新登入");
    user.cats = this.cats;
    this.write(users);
  }

  delete() {
    const users = this.read();
    users.delete(this.name);
    this.write(users);
    this.logout();
  }
}
