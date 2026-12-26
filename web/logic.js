const FPS = 30;
const TREASURE_BONUS = 2.5;
const CD_REDUCTION = 174 + 90;
const MIN_CD = 60;
const MONEY_BONUS = 3.95;
const TREASURE_TRAITS = 0b1111111;
const TALENT_FORM = 2;
const AREA = 2, LONG_DISTANCE = 4, OMNI = 8;

const ABILITY_TEXT = {
  1: "體力 {0}% 以下時攻擊力上升 {1}%",
  2: "{0}% 死前存活",
  3: "善於攻城（傷害 ×4）",
  4: "{0}% 會心一擊",
  5: "終結不死",
  6: "靈魂攻擊",
  7: "{0}% 破壞護盾",
  8: "{0}% 破壞惡魔盾",
  9: "{0}% 渾身一擊（攻擊力上升 {1}%）",
  10: "得到很多金錢",
  11: "鋼鐵特性",
  12: "{0}% 發射 Lv{1} 小波動",
  13: "{0}% 發射 Lv{1} 波動",
  14: "{0}% 發射 Lv{3} 小烈波（位置 {1}~{2}）",
  15: "{0}% 發射 Lv{3} 烈波（位置 {1}~{2}）",
  16: "波動滅止",
  17: "超生命體特效",
  18: "超獸特效（{0}% 攻擊無效 {1s}）",
  19: "終結魔女",
  20: "終結使徒",
  21: "{0}% 使攻擊力降到 {1}%，持續 {2b}",
  22: "{0}% 使動作停止 {1b}",
  23: "{0}% 使動作變慢 {1b}",
  24: "只能攻擊目標屬性",
  25: "善於攻擊",
  26: "很耐打",
  27: "超耐打",
  28: "超大傷害",
  29: "極度傷害",
  30: "{0}% 打飛",
  31: "{0}% 傳送",
  32: "{0}% 攻擊無效 {1b}",
  33: "{0}% 詛咒 {1b}",
  37: "一次攻擊",
  40: "烈波反擊",
  42: "超賢者特效",
  43: "召喚精靈",
  44: "鋼鐵殺手（減少目前體力 {0}%）",
  45: "{0}% 發出爆波",
  46: "怪人特效",
  47: "{0}% 延遲（減少 {1}% 生產進度）",
  48: "縮短生產時間 {0}%",
  50: "體力 {0}% 以下時妨害效果增強",
};

const ENEMY_ABILITY_TEXT = {
  ...ABILITY_TEXT,
  34: "進入射程時鑽地 {1} 距離（{0} 次）",
  35: "擊倒 {1s}後以 {2}% 體力復活（{0} 次）",
  36: "{0}% 毒擊（減少角色最大體力的 {1}%）",
  38: "護盾 {0}",
  39: "惡魔盾 {0}（擊退時恢復 {1}%）",
  41: "死後 {0}% 發射 Lv{3} 烈波（位置 {1}~{2}）",
};

const TALENT_TO_ABILITY = {
  1: 21, 2: 22, 3: 23, 4: 24, 5: 25, 6: 26, 7: 28, 8: 30,
  10: 1, 11: 2, 12: 3, 13: 4, 14: 5, 15: 7, 16: 10, 17: 13,
  23: 16, 50: 9, 51: 32, 56: 15, 58: 8, 59: 6, 60: 33, 62: 12,
  63: 17, 64: 18, 65: 14, 66: 42, 67: 45, 68: 40, 72: 48,
};

const TALENT_TO_RESIST = {18: 0, 19: 1, 20: 2, 21: 3, 22: 4, 24: 8, 30: 6, 52: 7, 54: 5};

const TALENT_TEXT = {
  25: "成本減少 {0} 元",
  26: "生產加快 {0b}",
  27: "移動速度增加 {0}",
  28: "擊退次數增加 {0}",
  31: "基本攻擊力上升 {0}%",
  32: "基本體力上升 {0}%",
  61: "攻擊間隔縮短 {0}%",
  70: "基本攻擊力上升+ {0}%",
  71: "基本體力上升+ {0}%",
};

const isTraitTalent = number => number >= 33 && number <= 43 || number === 57;

export const comma = value => typeof value === "number" ? value.toLocaleString("en-US") : value;

export function show(number, digits) {
  const half = number * 2 ** (digits + 1);
  let result = Number(number.toFixed(digits));
  if (Number.isInteger(half) && half % 2) {
    const low = Math.floor(number * 10 ** digits);
    result = (low % 2 ? low + 1 : low) / 10 ** digits;
  }
  return String(Number(result.toPrecision(6)));
}

const roundHalfUp = number => Math.floor(number + 0.5);
const sum = numbers => numbers.reduce((total, number) => total + number, 0);
const showRange = (low, high) => low === high ? `${low}` : `${low}→${high}`;
const seconds = (low, high = low) => showRange(show(low / FPS, 2), show(high / FPS, 2)) + " 秒";
const isBoosted = trait => Boolean(trait & TREASURE_TRAITS && !(trait & ~TREASURE_TRAITS));
export const pickNames = (bits, names) => names.filter((_, i) => bits >> i & 1);

function fillText(text, values, boosted = false) {
  values.forEach((pair, i) => {
    const longer = pair.map(v => boosted ? Math.floor(v * 6 / 5) : v);
    text = text.replaceAll(`{${i}b}`, seconds(...longer))
      .replaceAll(`{${i}s}`, seconds(...pair))
      .replaceAll(`{${i}}`, showRange(...pair));
  });
  return text;
}

export function normalize(text) {
  return text.normalize("NFKC").toLowerCase().replace(/\s+/gu, "")
    .replaceAll("臺", "台").replaceAll("説", "說");
}

function compare(a, b) {
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
  }
  return a.length - b.length;
}

function similarity(a, b) {
  const matches = (aLow, aHigh, bLow, bHigh) => {
    let bestA = aLow, bestB = bLow, size = 0;
    let row = {};
    for (let i = aLow; i < aHigh; i++) {
      const next = {};
      for (let j = bLow; j < bHigh; j++) {
        if (a[i] !== b[j]) continue;
        const length = next[j] = (row[j - 1] || 0) + 1;
        if (length > size) [bestA, bestB, size] = [i - length + 1, j - length + 1, length];
      }
      row = next;
    }
    if (!size) return 0;
    return size + matches(aLow, bestA, bLow, bestB) + matches(bestA + size, aHigh, bestB + size, bHigh);
  };
  return 2 * matches(0, a.length, 0, b.length) / (a.length + b.length);
}

function closeNames(key, names) {
  const word = [...key];
  const result = [];
  for (const name of new Set(names.map(n => n[0]))) {
    const letters = [...name];
    if (2 * Math.min(letters.length, word.length) < 0.5 * (letters.length + word.length)) continue;
    const score = similarity(letters, word);
    if (score >= 0.5) result.push([score, name]);
  }
  return result.sort((a, b) => compare(b, a)).slice(0, 5).map(pair => pair[1]);
}

function searchNames(names, text, limit) {
  const key = normalize(text);
  if (!key) return [];
  const found = new Map();
  for (const [name, place] of names) {
    const score = name === key ? 0 : name.startsWith(key) ? 1 : name.includes(key) ? 2 : -1;
    if (score < 0) continue;
    const rank = [score, [...name].length, ...place];
    const old = found.get(String(place));
    if (!old || compare(rank, old.rank) < 0) found.set(String(place), {rank, place});
  }
  if (!found.size) {
    const close = closeNames(key, names);
    for (const [name, place] of names) {
      const index = close.indexOf(name);
      if (index >= 0 && !found.has(String(place))) found.set(String(place), {rank: [index, 0, ...place], place});
    }
  }
  return [...found.values()].sort((a, b) => compare(a.rank, b.rank)).slice(0, limit).map(item => item.place);
}

function attackType(form) {
  const parts = [form.type & AREA ? "範圍攻擊" : "單體攻擊"];
  if (form.type & (LONG_DISTANCE | OMNI)) {
    const zones = form.ld_start.slice(0, form.ld_length.length).map((start, i) => {
      const [low, high] = [start, start + form.ld_length[i]].sort((a, b) => a - b);
      return `${low}~${high}`;
    });
    const kind = form.type & OMNI ? "全方位攻擊" : "遠距攻擊";
    parts.push(kind + " " + [...new Set(zones)].join("、"));
  }
  return parts.join("・");
}

export class CatDatabase {
  constructor(data) {
    this.data = data;
    this.cats = data.cats;
    this.names = [];
    this.cats.forEach((cat, catId) => cat.forms.forEach((form, formId) => {
      for (const name of new Set([form.name, form.jp])) {
        if (name) this.names.push([normalize(name), [catId, formId]]);
      }
    }));
  }

  search(text, limit = 50) {
    return searchNames(this.names, text, limit);
  }

  levelMultiplier(catId, level) {
    let multiplier = 0.8, start = 0;
    for (const percent of this.data.level_curves[this.cats[catId].curve]) {
      if (level <= start) break;
      multiplier += Math.min(level - start, 10) * (percent / 100);
      start += 10;
    }
    return multiplier;
  }

  stats(catId, formId, level) {
    const cat = this.cats[catId], form = cat.forms[formId];
    level = Math.max(1, Math.min(level, cat.max_level));
    const multiplier = this.levelMultiplier(catId, level);
    const grow = base => Math.floor(roundHalfUp(base * multiplier) * TREASURE_BONUS);
    const hits = form.atk.filter((atk, i) => i === 0 || atk).map(grow);
    const attack = sum(hits);
    return {
      id: catId, name: form.name, jp: form.jp, desc: form.desc,
      rarity: this.data.rarities[cat.rarity],
      level, max_level: cat.max_level,
      hp: grow(form.hp), attack, hits,
      dps: roundHalfUp(attack * FPS / form.freq),
      range: form.range, speed: form.speed, kb: form.kb,
      cost: Math.floor(form.price * 3 / 2),
      freq: seconds(form.freq),
      cd: seconds(Math.max(MIN_CD, form.cd - CD_REDUCTION)),
      attack_type: attackType(form),
      traits: pickNames(form.trait, this.data.traits),
      abilities: this.abilities(form),
      immunes: pickNames(form.immunity, this.data.immunes),
      talents: this.talents(catId, formId),
    };
  }

  abilities(form) {
    const boosted = isBoosted(form.trait);
    return form.abilities.filter(([number]) => ABILITY_TEXT[number])
      .map(([number, values]) => fillText(ABILITY_TEXT[number], values.map(v => [v, v]), boosted));
  }

  talents(catId, formId) {
    const result = {traits: [], normal: [], super: []};
    const cat = this.cats[catId], talents = cat.talents;
    if (!talents || !talents.items) return result;
    const form = cat.forms[Math.max(formId, TALENT_FORM)];
    const boosted = isBoosted(form.trait | talents.trait);
    result.traits = pickNames(talents.trait, this.data.traits);
    for (const talent of talents.items) {
      let text = this.talentText(talent, form, boosted);
      if (talent.max_level > 1) text += `（最高 Lv${talent.max_level}）`;
      result[talent.super ? "super" : "normal"].push(text);
    }
    return result;
  }

  talentText(talent, form, boosted) {
    const number = talent.type, name = this.data.talent_names[number];
    const ability = TALENT_TO_ABILITY[number];
    if (ability) {
      const old = form.abilities.findLast(pair => pair[0] === ability)?.[1];
      const [low, high] = [0, 1].map(i => talentAbility(ability, talent.values.map(pair => pair[i]), old));
      return fillText(ABILITY_TEXT[ability], low.map((v, i) => [v, high[i]]), boosted);
    }
    if (number in TALENT_TO_RESIST) {
      const resist = this.data.resists[TALENT_TO_RESIST[number]];
      return resist.replaceAll("$ %", showRange(...talent.values[0]) + "%");
    }
    if (number in TALENT_TEXT) {
      let values = talent.values;
      if (number === 25) values = [values[0].map(v => Math.floor(v * 3 / 2))];
      return fillText(TALENT_TEXT[number], values);
    }
    if (isTraitTalent(number)) return "新增屬性：" + name.replace(/^屬性 /, "");
    return name;
  }
}

function talentAbility(ability, [a, b, c, d], old) {
  old = old?.length ? old : [0, 0, 0, 0];
  const quarter = number => Math.floor(number / 4);
  if (ability === 21) return [a + old[0], (c ? 100 - c : 0) + old[1], b + old[2]];
  if (ability === 1) return [old[0] || 100 - a, b + old[1]];
  if ([14, 15].includes(ability)) return [a + old[0], quarter(c), quarter(c) + quarter(d), b + old[3]];
  if (ability === 45) return [a + old[0], quarter(b), quarter(b + c)];
  if ([18, 48].includes(ability)) return [a, b];
  if ([2, 4, 7, 8, 30].includes(ability)) return [a + old[0]];
  if ([9, 12, 13, 22, 23, 32, 33].includes(ability)) return [a + old[0], b + old[1]];
  return [];
}

export function catImage(cat, catId, formId) {
  return formId < cat.eggs.length ? `s/${cat.eggs[formId]}/${formId}.png` : `u/${catId}/${formId}.png`;
}

export const enemyImage = enemyId => `e/${enemyId}/0.png`;

const WARP = 31, BURROW = 34, REVIVE = 35, DEMON_SHIELD = 39, ALIEN = 5;

export class EnemyDatabase {
  constructor(data) {
    this.data = data;
    this.enemies = data.enemies;
    this.names = [];
    this.enemies.forEach((enemy, enemyId) => {
      for (const name of new Set([enemy.name, enemy.jp])) {
        if (name) this.names.push([normalize(name), [enemyId]]);
      }
    });
  }

  search(text, limit = 50) {
    if (!normalize(text)) return this.enemies.map((_, enemyId) => [enemyId]);
    return searchNames(this.names, text, limit);
  }

  traits(enemy) {
    const names = pickNames(enemy.trait, this.data.traits);
    if (enemy.star === 1 && enemy.trait >> ALIEN & 1) {
      names[names.indexOf(this.data.traits[ALIEN])] = this.data.star_alien;
    }
    return names;
  }

  stats(enemyId, percent, attackPercent = null) {
    const enemy = this.enemies[enemyId];
    percent = Math.max(1, percent);
    attackPercent = attackPercent ?? percent;
    const grow = (base, times = percent) => roundHalfUp(base * times / 100);
    const hits = enemy.atk.filter((atk, i) => i === 0 || atk).map(atk => grow(atk, attackPercent));
    const attack = sum(hits);
    return {
      id: enemyId, name: enemy.name, jp: enemy.jp, desc: enemy.desc,
      percent, attack_percent: attackPercent,
      hp: grow(enemy.hp), attack, hits,
      dps: roundHalfUp(attack * FPS / enemy.freq),
      range: enemy.range, speed: enemy.speed, kb: enemy.kb,
      money: Math.floor(enemy.money * MONEY_BONUS),
      freq: seconds(enemy.freq),
      windup: seconds(enemy.windup),
      attack_type: attackType(enemy),
      traits: this.traits(enemy),
      immunes: pickNames(enemy.immunity, this.data.immunes),
      abilities: this.abilities(enemy, grow),
    };
  }

  abilities(enemy, grow) {
    const lines = [];
    for (const [number, original] of enemy.abilities) {
      let text = ENEMY_ABILITY_TEXT[number];
      if (!text) continue;
      const values = [...original];
      if (number === WARP) {
        text = `{0}% 往${values[2] < 0 ? "前" : "後"}傳送 {2} 距離，持續 {1s}`;
        values[2] = Math.abs(values[2]);
      } else if ([BURROW, REVIVE].includes(number) && values[0] === -1) {
        text = text.replace("{0} 次", "無限次");
      } else if (number === DEMON_SHIELD) {
        values[0] = grow(values[0]);
      }
      lines.push(fillText(text, values.map(v => [v, v])));
    }
    return lines;
  }
}

const MAIN = 3, DOJO = 5, RANKING = 7, CATAMIN = 10, POINT = 19;
const LEGENDS = [0, 9, 16], NO_SWEEP = [5, 7, 8, 15];
const XP_BONUS = 4.7;
const WORLD_MAP = 3000;
const MOONS = {3000047: 0, 3000049: 1, 3000050: 2};
const NO_CONTINUE = 1, CASTLE_SHIELD = 2, CASTLE_GROWS = 8;
const MAP_NO_SWEEP = 2, MAP_CLOSED = 16, MAP_MONEY = 32;

const thousand = number => Math.floor(number / 1000);
const showSeconds = frames => show(frames / FPS, 2);
const showPercent = number => number >= 100000 ? `${show(number / 10000, 2)} 萬%` : `${number}%`;

function mergeLimits(limits) {
  const result = {rare: 0, num: 0, line: 0, min: 0, max: 0, group: 0};
  for (const [, , rare, num, line, low, high, group] of limits) {
    if (rare) result.rare = result.rare ? result.rare & rare : rare;
    for (const [key, value] of [["num", num], ["max", high]]) {
      if (value) result[key] = result[key] ? Math.min(result[key], value) : value;
    }
    result.line |= line;
    result.min = Math.max(result.min, low);
    result.group ||= group;
  }
  return result;
}

export class StageDatabase {
  constructor(data, enemies) {
    this.data = data;
    this.enemies = enemies;
    this.stages = data.stages;
    this.maps = data.maps;
    this.mapStarts = new Map();
    this.mapSizes = new Map();
    this.stages.forEach((stage, index) => {
      const number = thousand(stage.id);
      if (!this.mapStarts.has(number)) this.mapStarts.set(number, index);
      this.mapSizes.set(number, (this.mapSizes.get(number) || 0) + 1);
    });
    const both = item => [...new Set([item.name, item.jp].filter(Boolean).map(normalize))];
    this.names = [];
    this.stages.forEach((stage, index) => {
      const place = [index], names = both(stage);
      for (const mapName of both(this.mapOf(stage))) {
        this.names.push([mapName, place]);
        for (const name of names) this.names.push([mapName + name, place]);
      }
      for (const name of names) this.names.push([name, place]);
    });
  }

  search(text, limit = 200) {
    if (!normalize(text)) return [...this.mapSizes.keys()].map(number => [null, number]);
    return searchNames(this.names, text, limit);
  }

  mapOf(stage) {
    return this.maps[thousand(stage.id)];
  }

  stageName(index) {
    return this.stages[index].name || this.stages[index].jp || "沒有名字的關卡";
  }

  nameOfMap(number) {
    return this.maps[number].name || this.maps[number].jp;
  }

  mapName(index) {
    return this.nameOfMap(thousand(this.stages[index].id));
  }

  stars(index) {
    const number = this.stages[index].id;
    const crowns = this.mapOf(this.stages[index]).stars;
    if (number in MOONS) return [[`第 ${MOONS[number] + 1} 章`, crowns[MOONS[number]]]];
    const world = thousand(number) === WORLD_MAP && number < Math.min(...Object.keys(MOONS).map(Number));
    return crowns.map((crown, i) => [world ? `第 ${i + 1} 章` : `${i + 1}★`, crown]);
  }

  stats(index, star) {
    const stage = this.stages[index], area = this.mapOf(stage);
    const group = Math.floor(stage.id / 1000000);
    const stars = this.stars(index);
    star = Math.max(1, Math.min(star, stars.length));
    const crown = stars[star - 1][1];
    const damage = this.countsDamage(stage);
    const lines = stage.lines.map(line => this.enemyLine(line, crown, damage));
    return {
      id: stage.id, name: this.stageName(index),
      group: this.data.groups[group], map: this.mapName(index),
      star, stars, crown: `${crown}%`,
      hp: stage.flags & CASTLE_GROWS ? Math.floor(stage.hp * crown / 100) : stage.hp,
      energy: this.energy(stage, group),
      xp: this.xp(stage, group),
      len: stage.len, max: stage.max,
      diff: stage.diff === null ? "未知" : show(stage.diff, 6),
      kinds: new Set(lines.map(line => line.enemy)).size,
      continue: stage.flags & NO_CONTINUE ? "不可以" : "可以",
      lines,
      rewards: this.rewards(stage),
      limits: this.limits(stage, star),
      notes: this.notes(stage, area, group, lines.some(line => line.base)),
    };
  }

  enemyOrder(index) {
    const lines = [...this.stages[index].lines].sort((a, b) => !a[6] - !b[6]);
    return [...new Set(lines.map(line => line[0]))];
  }

  countsDamage(stage) {
    const group = Math.floor(stage.id / 1000000);
    if (group === DOJO || group === RANKING) return true;
    return group === POINT && stage.lines.some(line => line[5] > 100);
  }

  enemyLine(line, crown, damage) {
    const [enemy, count, start, waitMin, waitMax, castle, boss, base, baseHp, baseAttack, kills] = line;
    const hp = Math.floor(baseHp * crown / 100);
    const attack = base ? baseAttack : Math.floor(baseAttack * crown / 100);
    const name = this.enemies[enemy].name + (base ? "（敵城）" : boss ? "（魔王）" : "");

    let when;
    if (base) when = "一開始";
    else if (damage) when = castle ? `傷害 ${comma(castle)}` : "一開始";
    else when = `${Math.min(castle, 100)}%`;
    if (kills !== undefined) when = (castle >= 100 ? "" : when + "・") + `貓倒 ${kills} 隻`;

    let first;
    if (start < 0) first = `達標後 ${showSeconds(-start)} 秒`;
    else if (castle < 100 && !base && !damage) first = "達標馬上";
    else first = showSeconds(start) + " 秒";

    let wait = "—";
    if (waitMin) {
      wait = showSeconds(waitMin);
      if (waitMax && waitMax !== waitMin) wait += "~" + showSeconds(waitMax);
      wait += " 秒";
    }
    return {
      enemy, name, boss: Boolean(boss), base: Boolean(base), hp, attack,
      percent: hp === attack ? showPercent(hp) : `${showPercent(hp)}／${showPercent(attack)}`,
      count: count || "無限", castle: when, start: first, wait,
    };
  }

  energy(stage, group) {
    const energy = stage.energy;
    if (group === CATAMIN) return `喵力達${"ABC"[thousand(energy)]} ×${energy % 1000}`;
    if (energy > 1000) return `${this.data.rewards[thousand(energy)]} ×${energy % 1000}`;
    return energy;
  }

  xp(stage, group) {
    if (group === MAIN) return 1000 + Math.min(stage.id % 1000, 47) * 300;
    return Math.floor(stage.xp * (LEGENDS.includes(group) ? 9 : 1) * XP_BONUS);
  }

  chances(stage) {
    const numbers = stage.drop.map(drop => drop[0]);
    const total = sum(numbers), rand = stage.rand;
    if (total === 1000) return numbers.map(n => n / 10);
    if (rand === -3) return numbers.map(() => Math.floor(100 / numbers.length));
    if (total > 100 && (rand === 0 || rand === 1)) {
      let rest = 100;
      return numbers.map((n, i) => {
        if (i === 0 && n === 100) return 100;
        const chance = rest * n / 100;
        rest -= chance;
        return chance;
      });
    }
    if (rand === -4) return numbers.map(n => n * 100 / total);
    return numbers;
  }

  rewards(stage) {
    if (!stage.drop?.length) return [];
    const result = [], chances = this.chances(stage);
    stage.drop.forEach(([, item, count], i) => {
      if (!chances[i]) return;
      let text = `${this.data.rewards[item] ?? "未知的獎勵"} ×${comma(count)}（${show(chances[i], 1)}%`;
      if (stage.rand === -3 || i === 0 && ([1, 2].includes(stage.rand) || item >= 1000 && item < 30000)) {
        text += "，限一次";
      }
      result.push(text + "）");
    });
    return result;
  }

  limitOf(stage, star) {
    return mergeLimits(this.mapOf(stage).limit.filter(limit =>
      [-1, star - 1].includes(limit[0]) && [-1, stage.id % 1000].includes(limit[1])));
  }

  limits(stage, star) {
    const limit = this.limitOf(stage, star), result = [];
    if (limit.rare) result.push("只能用" + pickNames(limit.rare, this.data.rarities).join("、"));
    if (limit.num) result.push(`最多出戰 ${limit.num} 隻`);
    if (limit.min) result.push(`成本要 ${limit.min} 元以上`);
    if (limit.max) result.push(`成本要 ${limit.max} 元以下`);
    if (limit.line) result.push("只能用出陣列表第 1 頁");
    if (limit.group) {
      const [kind, names] = this.data.limit_groups[limit.group];
      result.push((kind === 2 ? "不能用：" : "只能用：") + names.join("、"));
    }
    return result;
  }

  notes(stage, area, group, enemyCastle) {
    const result = [];
    if (enemyCastle) result.push("敵城本身就是敵人，體力要看「出場敵人」裡寫「敵城」的那一個");
    if (stage.flags & CASTLE_SHIELD) result.push("不能速攻（敵城有護盾）");
    if (NO_SWEEP.includes(group) || area.flags & MAP_NO_SWEEP) result.push("不能掃蕩");
    if (area.flags & MAP_MONEY) result.push("打倒敵人可以拿到錢");
    if (area.flags & MAP_CLOSED) result.push("日版已經不再開放這張地圖");
    return result.concat([area.special, area.combos].filter(Boolean));
  }
}

const SAME_STATS = [
  ["體力", "hp", true], ["攻擊力", "attack", true], ["DPS", "dps", true],
  ["射程", "range", true], ["速度", "speed", true], ["擊退", "kb", true],
];
export const CAT_STATS = [...SAME_STATS, ["成本", "cost", false], ["攻擊頻率", "freq", false], ["再生產", "cd", false]];
export const ENEMY_STATS = [...SAME_STATS, ["掉落金錢", "money", true], ["攻擊頻率", "freq", false], ["攻擊前搖", "windup", false]];

export class Ranking {
  constructor(catDb, enemyDb, stageDb) {
    this.catDb = catDb;
    this.enemyDb = enemyDb;
    const walkers = new Set();
    for (const stage of stageDb.stages) for (const line of stage.lines) if (!line[7]) walkers.add(line[0]);
    this.walkers = [...walkers].sort((a, b) => a - b);
    this.cats = [...catDb.cats.keys()].filter(i => catDb.cats[i].forms[0].price);
    const used = {
      cat: new Set(this.cats.flatMap(i => catDb.cats[i].forms.flatMap(form => this.catTraits(form)))),
      enemy: new Set(this.walkers.flatMap(i => this.enemyTraits(i))),
    };
    const order = [...catDb.data.traits, enemyDb.data.star_alien];
    this.traitNames = {cat: order.filter(name => used.cat.has(name)), enemy: order.filter(name => used.enemy.has(name))};
  }

  catTraits(form) {
    return pickNames(form.trait, this.catDb.data.traits);
  }

  enemyTraits(number) {
    return this.enemyDb.traits(this.enemyDb.enemies[number]);
  }

  rankCats(key, high, level, rarity = null, trait = null, limit = 100) {
    const rows = [];
    for (const catId of this.cats) {
      const cat = this.catDb.cats[catId];
      if (rarity !== null && cat.rarity !== rarity) continue;
      let best = null;
      cat.forms.forEach((form, formId) => {
        if (trait && !this.catTraits(form).includes(trait)) return;
        const stats = this.catDb.stats(catId, formId, level);
        const value = key === "freq" ? form.freq : key === "cd" ? Math.max(MIN_CD, form.cd - CD_REDUCTION) : stats[key];
        if (!best || value === best.value || value > best.value === high) {
          best = {
            place: [catId, formId], name: stats.name, value, text: comma(stats[key]),
            info: `${stats.rarity}・Lv ${stats.level}・第 ${formId + 1} 型態`,
          };
        }
      });
      if (best) rows.push(best);
    }
    return givePlaces(rows, high, limit);
  }

  rankEnemies(key, high, trait = null, limit = 100) {
    const rows = [];
    for (const number of this.walkers) {
      const traits = this.enemyTraits(number);
      if (trait && !traits.includes(trait)) continue;
      const stats = this.enemyDb.stats(number, 100);
      rows.push({
        place: [number], name: stats.name,
        value: ["freq", "windup"].includes(key) ? this.enemyDb.enemies[number][key] : stats[key],
        text: comma(stats[key]), info: traits.join("、") || "沒有屬性",
      });
    }
    return givePlaces(rows, high, limit);
  }
}

function givePlaces(rows, high, limit) {
  rows.sort((a, b) => (high ? b.value - a.value : a.value - b.value) || compare(a.place, b.place));
  rows.forEach((row, i) => {
    row.rank = i && rows[i - 1].value === row.value ? rows[i - 1].rank : i + 1;
  });
  return rows.slice(0, limit);
}

const DRAWS = 100;

export class GachaDatabase {
  constructor(data) {
    this.data = data;
  }

  lines(catId, limit = 4) {
    const chances = this.data.chances[catId] ?? [];
    const result = chances.slice(0, limit).map(([pool, percent]) => {
      const text = show(percent, percent >= 1 ? 2 : 4);
      const many = (1 - (1 - percent / 100) ** DRAWS) * 100;
      return `${this.data.pools[pool]}：${text}%（抽 ${DRAWS} 次約 ${many.toFixed(0)}% 會中）`;
    });
    if (chances.length > limit) result.push(`還有 ${chances.length - limit} 個轉蛋池也抽得到`);
    if (!chances.length) result.push("轉蛋抽不到");
    if (this.data.obtain[catId]) result.push("取得方法：" + this.data.obtain[catId]);
    return result;
  }
}

const SIGN_GIRL = 21;
const METAL = 3;

const HUNTERS = [
  [20, 9, 5, 5], [19, 10, 5, 10], [18, 13, 2.5, 1 / 0.6],
  [17, 14, 1.6, 1 / 0.7], [42, 15, 1.2, 2], [46, 16, 2.5, 2.5],
];

const STRONGER = [[28, 4, 3], [29, 6, 5], [25, 1.8, 1.5]];
const TOUGHER = [[26, 5, 4], [27, 7, 6], [25, 2.5, 2]];

const CONTROLS = [[22, "停止", 1, 1], [23, "變慢", 0.6, 2], [30, "打飛", 0.6, 3], [21, "攻擊力下降", 0.5, 5]];

const THREATS = {12: 0, 13: 0, 22: 1, 23: 2, 30: 3, 14: 4, 15: 4, 41: 4, 21: 5, 31: 6, 33: 7, 36: 8, 45: 10, 47: 11};

const TEAM = [["damage", "輸出", 5], ["control", "妨害", 2], ["wall", "擋牆", 3]];
const SUICIDE = 37, ONLY_TARGET = 24, CRIT = 4, METAL_KILLER = 44, KNOCK = 30;
const WALL_COST = 1200, WALL_SECONDS = 15;

const WORDS = {
  damage: [[25, "善於攻擊"], [28, "超大傷害"], [29, "極度傷害"]],
  wall: [[25, "善於攻擊"], [26, "很耐打"], [27, "超耐打"]],
  control: CONTROLS,
};

export class Advisor {
  constructor(catDb, enemyDb, stageDb) {
    this.catDb = catDb;
    this.enemyDb = enemyDb;
    this.stageDb = stageDb;
  }

  enemies(index, star) {
    const lines = this.stageDb.stats(index, star).lines;
    const walkers = lines.filter(line => !line.base && line.enemy !== SIGN_GIRL);
    const weights = new Map();
    for (const line of walkers.length ? walkers : lines) {
      const hp = this.enemyDb.enemies[line.enemy].hp * line.hp / 100;
      const count = line.count === "無限" ? 5 : Math.min(line.count, 5);
      const weight = Math.sqrt(hp * count) * (line.boss ? 2 : 1);
      weights.set(line.enemy, Math.max(weight, weights.get(line.enemy) ?? 0));
    }
    const total = sum([...weights.values()]);
    return [...weights.keys()].sort((a, b) => a - b).map(number => [number, weights.get(number) / total]);
  }

  allowed(limit, catId) {
    const cat = this.catDb.cats[catId];
    const cost = Math.floor(cat.forms[0].price * 3 / 2);
    if (!cost) return false;
    if (limit.rare && !(limit.rare >> cat.rarity & 1)) return false;
    if (limit.min && cost < limit.min || limit.max && cost > limit.max) return false;
    if (limit.group) {
      const [kind, names] = this.stageDb.data.limit_groups[limit.group];
      return names.includes(cat.forms[0].name) === (kind !== 2);
    }
    return true;
  }

  power(form, abilities, enemy) {
    let attack = 1, tough = 1;
    for (const [number, trait, stronger, tougher] of HUNTERS) {
      if (abilities.has(number) && enemy.trait >> trait & 1) {
        attack *= stronger;
        tough *= tougher;
      }
    }
    const target = form.trait & enemy.trait;
    if (target) {
      const column = target & TREASURE_TRAITS ? 1 : 2;
      for (const row of STRONGER) if (abilities.has(row[0])) attack *= row[column];
      for (const row of TOUGHER) if (abilities.has(row[0])) tough *= row[column];
    } else if (abilities.has(ONLY_TARGET)) {
      attack = 0;
    }
    const crit = abilities.has(CRIT) ? abilities.get(CRIT)[0] / 100 : 0;
    if (enemy.trait >> METAL & 1) attack *= 2 * crit + (abilities.has(METAL_KILLER) ? 0.5 : 0);
    else attack *= 1 + crit;
    return [attack, tough];
  }

  score(catId, formId, level, enemies, threats) {
    const cat = this.catDb.cats[catId], form = cat.forms[formId];
    const abilities = new Map(form.abilities);
    const multiplier = this.catDb.levelMultiplier(catId, Math.max(1, Math.min(level, cat.max_level)));
    const hp = form.hp * multiplier;
    const dps = sum(form.atk) * multiplier * FPS / form.freq;
    const wait = Math.max(MIN_CD, form.cd - CD_REDUCTION) / FPS;
    const cost = Math.floor(form.price * 3 / 2);

    let damage = 0, control = 0, wall = 0;
    for (const [number, weight] of enemies) {
      const enemy = this.enemyDb.enemies[number];
      const [attack, tough] = this.power(form, abilities, enemy);
      const reach = form.range > enemy.range ? 1 : 0.45;
      damage += weight * dps * attack * reach;
      wall += weight * hp * tough;
      if (form.trait & enemy.trait) {
        for (const [ability, , useful, immune] of CONTROLS) {
          if (abilities.has(ability) && !(enemy.immunity >> immune & 1)) {
            control += weight * useful * reach * uptime(ability, abilities.get(ability), form);
          }
        }
      }
    }
    let safe = 1;
    for (const [immune, weight] of threats) if (form.immunity >> immune & 1) safe += 0.4 * weight;
    const patience = 1 / (1 + wait / 200);
    if (form.type & AREA) damage *= 1.3;
    if (abilities.has(SUICIDE)) damage *= 0.1;
    const cheap = cost <= WALL_COST && wait <= WALL_SECONDS;
    return {
      damage: damage * safe * patience,
      control: control * safe * patience,
      wall: cheap ? wall * safe / (wait + 2) / Math.sqrt(cost) : 0,
    };
  }

  recommend(index, star, owned = null) {
    const stage = this.stageDb.stages[index];
    star = Math.max(1, Math.min(star, this.stageDb.stars(index).length));
    const limit = this.stageDb.limitOf(stage, star);
    const enemies = this.enemies(index, star);
    const found = new Map();
    for (const [number, weight] of enemies) {
      const kinds = this.enemyDb.enemies[number].abilities.map(pair => THREATS[pair[0]]).filter(kind => kind !== undefined);
      for (const immune of new Set(kinds)) found.set(immune, (found.get(immune) ?? 0) + weight);
    }
    const threats = [...found].sort((a, b) => a[0] - b[0]);
    owned ??= this.catDb.cats.map(cat => [cat.forms.length, 30]);

    const scores = [];
    for (const [key, [form, level]] of Object.entries(owned)) {
      const catId = Number(key);
      if (this.allowed(limit, catId)) {
        scores.push({catId, formId: form - 1, level, score: this.score(catId, form - 1, level, enemies, threats)});
      }
    }
    const used = new Set();
    return TEAM.map(([key, role, count]) => {
      const rows = scores.filter(row => !used.has(row.catId) && row.score[key] > 0)
        .sort((a, b) => b.score[key] - a.score[key] || a.catId - b.catId).slice(0, count);
      return {role, cats: rows.map(({catId, formId, level}) => {
        used.add(catId);
        const cat = this.catDb.cats[catId];
        return {
          place: [catId, formId], name: cat.forms[formId].name, level: Math.min(level, cat.max_level),
          reasons: this.reasons(key, catId, formId, enemies, threats),
        };
      })};
    });
  }

  reasons(key, catId, formId, enemies, threats) {
    const form = this.catDb.cats[catId].forms[formId];
    const abilities = new Map(form.abilities);
    const traits = this.catDb.data.traits;
    const every = enemies.reduce((bits, [number]) => bits | this.enemyDb.enemies[number].trait, 0);
    const result = [];

    const targets = pickNames(form.trait & every, traits).join("、");
    const words = WORDS[key].filter(row => abilities.has(row[0])).map(row => row[1]);
    if (targets && words.length) result.push(`對${targets}：${words.join("、")}`);
    const hunted = HUNTERS.filter(row => abilities.has(row[0]) && every >> row[1] & 1).map(row => traits[row[1]]);
    if (hunted.length) result.push("專門對付" + hunted.join("、"));
    if (every >> METAL & 1 && abilities.has(CRIT)) {
      result.push(`${abilities.get(CRIT)[0]}% 會心一擊，打得動鋼鐵敵人`);
    }
    const [mainId] = enemies.reduce((best, pair) => pair[1] > best[1] ? pair : best);
    const main = this.enemyDb.enemies[mainId];
    if (key !== "wall" && form.range > main.range) {
      result.push(`射程 ${form.range}，比${main.name}的 ${main.range} 遠`);
    }
    const immunes = threats.filter(([i]) => form.immunity >> i & 1).map(([i]) => this.catDb.data.immunes[i]);
    if (immunes.length) result.push("不怕" + immunes.join("、"));
    if (key === "wall") {
      const wait = Math.max(MIN_CD, form.cd - CD_REDUCTION) / FPS;
      result.push(`${Math.floor(form.price * 3 / 2)} 元、${show(wait, 1)} 秒就能再生產`);
    }
    return result.length ? result : ["攻擊力高"];
  }
}

function uptime(ability, values, form) {
  const chance = values[0] / 100;
  return ability === KNOCK ? chance * 0.5 : chance * Math.min(1, values.at(-1) / form.freq);
}
