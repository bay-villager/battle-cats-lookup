import {
  Advisor, CAT_STATS, CatDatabase, ENEMY_STATS, EnemyDatabase, GachaDatabase, Ranking, StageDatabase,
  catImage, comma, enemyImage,
} from "./logic.js";
import {AccountError, Accounts, makeCode, readCode} from "./account.js";

const IMAGES = "https://battlecatsinfo.github.io/img/";
const ALL = "全部";

const CAT_ROWS = [
  ["體力", "hp"], ["攻擊力", "attack"], ["DPS", "dps"], ["射程", "range"], ["速度", "speed"], ["擊退", "kb"],
  ["成本", "cost"], ["攻擊頻率", "freq"], ["再生產", "cd"],
];
const ENEMY_ROWS = [
  ["體力", "hp"], ["攻擊力", "attack"], ["DPS", "dps"], ["射程", "range"], ["速度", "speed"], ["擊退", "kb"],
  ["掉落金錢", "money"], ["攻擊頻率", "freq"], ["攻擊前搖", "windup"],
];
const STAGE_ROWS = [
  ["敵城體力", "hp"], ["統率力", "energy"], ["經驗值", "xp"], ["戰線長度", "len"], ["敵人上限", "max"],
  ["難易度", "diff"], ["敵人種類", "kinds"], ["星級倍率", "crown"], ["接關", "continue"],
];

let cats, enemies, stages, ranking, gacha, advisor, accounts;

const state = {
  cat: {query: "", level: 30},
  enemy: {query: "", level: 100},
  stage: {query: "", view: "lines", onlyMine: true},
  rank: {who: "cat", cat: ["hp", true], enemy: ["hp", true], trait: ALL, rarity: ALL, level: 30},
  mine: {query: "", rarity: ALL, owned: false, level: 30, message: ""},
};

const page = document.getElementById("page");

function make(tag, options = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(options)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter(child => child !== null && child !== undefined));
  return node;
}

function picture(path, className, name) {
  const image = make("img", {className, alt: name, loading: "lazy", referrerPolicy: "no-referrer"});
  image.addEventListener("error", () => image.classList.add("broken"));
  image.src = IMAGES + path;
  return image;
}

const toggle = (text, active, onclick) => make("button", {type: "button", "aria-pressed": String(active), onclick}, text);
const bullets = (lines, empty) => lines.length
  ? make("ul", {className: "list"}, lines.map(line => make("li", {}, line)))
  : make("p", {}, empty);
const block = (title, content) => make("section", {className: "block"}, make("h3", {}, title), content);
const catPath = (catId, formId) => catImage(cats.cats[catId], catId, formId);

function statGrid(rows, stats) {
  return make("dl", {className: "stats"}, rows.map(([name, key]) =>
    make("div", {}, make("dt", {}, name), make("dd", {}, String(comma(stats[key]))))));
}

function select(value, options, onchange) {
  const box = make("select", {onchange: () => onchange(box.value)},
    options.map(option => make("option", {value: option}, option)));
  box.value = value;
  return box;
}

const readNumber = text => /^\d{1,9}$/.test(text) ? Number(text) : null;

function go(...parts) {
  location.hash = parts.join("/");
}

function swap(...parts) {
  history.replaceState(null, "", "#" + parts.join("/"));
  render();
}

function readPlace() {
  const [mode, ...rest] = location.hash.slice(1).split("/");
  return [mode in PAGES ? mode : "cat", rest.map(readNumber)];
}

function searchPanel(mode, {label, levelLabel, places, text, same, open, name, near = same}) {
  const mine = state[mode];
  if (name && !places().some(near)) mine.query = name;
  const list = make("ul", {className: "results", tabIndex: -1});
  const search = () => {
    mine.query = input.value;
    const found = places();
    if (mine.query.trim() && found.length) open(found[0]);
    else swap(mode);
  };
  const input = make("input", {
    type: "search", value: mine.query, autocomplete: "off", "data-key": "query",
    oninput: event => event.isComposing || search(),
    oncompositionend: search,
  });
  const found = places();
  list.append(...found.map(place => {
    const [name, detail] = text(place);
    return make("li", {}, make("button", {
      type: "button", "aria-pressed": String(same(place)), onclick: () => open(place),
    }, name + "　", make("small", {}, detail)));
  }));
  const boxes = [make("label", {}, label, input)];
  if (levelLabel) {
    const level = make("input", {
      type: "number", min: 1, value: mine.level, "data-key": "level",
      oninput: () => {
        const number = readNumber(level.value);
        if (number === null) return;
        mine.level = number;
        mine.changeLevel?.(number);
      },
    });
    boxes.push(make("label", {}, levelLabel, level));
  }
  requestAnimationFrame(() => {
    const active = list.querySelector('[aria-pressed="true"]');
    if (active) list.scrollTop = active.offsetTop - list.offsetTop - 60;
  });
  return [make("div", {className: "search"}, boxes), list];
}

const hintCard = text => make("div", {className: "card"}, make("p", {className: "hint"}, text));
const missingText = (query, hint, missing) => query.trim() ? missing : hint;

function fightLines(stats) {
  return [
    "攻擊方式：" + stats.attack_type,
    ...(stats.hits.length > 1 ? ["連續攻擊：" + stats.hits.map(comma).join(" + ")] : []),
    "屬性：" + (stats.traits.join("、") || "沒有"),
    "無效：" + (stats.immunes.join("、") || "沒有"),
  ];
}

function catPage([catId, form, level]) {
  const mine = state.cat;
  const cat = cats.cats[catId];
  const formId = cat ? Math.max(0, Math.min((form ?? 1) - 1, cat.forms.length - 1)) : 0;
  if (level) mine.level = level;
  mine.changeLevel = number => cat && swap("cat", catId, formId + 1, number);

  const left = searchPanel("cat", {
    label: "貓咪名稱（打一部分也可以）", levelLabel: "等級",
    places: () => cats.search(mine.query),
    text: ([c, f]) => [cats.cats[c].forms[f].name, `${cats.data.rarities[cats.cats[c].rarity]}・第 ${f + 1} 型態`],
    same: ([c, f]) => c === catId && f === formId,
    near: ([c]) => c === catId,
    name: cat?.forms[formId].name,
    open: ([c, f]) => swap("cat", c, f + 1, mine.level),
  });
  if (!cat) {
    left.push(hintCard(missingText(mine.query, "輸入貓咪名稱，數值就會自動出現", "找不到這隻貓，檢查一下有沒有打錯字")));
    return make("div", {className: "columns"}, make("div", {}, left));
  }

  const stats = cats.stats(catId, formId, mine.level);
  const talents = stats.talents;
  const normal = talents.traits.length ? ["附加屬性：" + talents.traits.join("、"), ...talents.normal] : talents.normal;
  left.push(make("div", {className: "card"},
    make("div", {className: "head"},
      picture(catPath(catId, formId), "picture", stats.name),
      make("div", {},
        make("h2", {}, stats.name),
        make("p", {}, `${stats.rarity}・No.${catId + 1}・Lv ${stats.level}（上限 ${stats.max_level}）`),
        make("div", {className: "choices"}, cat.forms.map((_, i) =>
          toggle(`第 ${i + 1} 型態`, i === formId, () => swap("cat", catId, i + 1, mine.level)))))),
    statGrid(CAT_ROWS, stats),
    bullets([...fightLines(stats), ...(stats.abilities.length ? stats.abilities : ["沒有"]).map(text => "能力：" + text)])));
  return make("div", {className: "columns"}, make("div", {}, left), make("div", {className: "card"},
    block("抽到的機率", bullets(gacha.lines(catId))),
    block("本能", bullets(normal, "沒有本能")),
    block("超本能", bullets(talents.super, "沒有超本能")),
    make("p", {className: "note"},
      "機率是那個轉蛋開放時，抽一次會中的機會；內容常常會換，以遊戲裡寫的為準。\n" +
      "「3→30」代表 1 級是 3，最高級是 30。本能要第 3 型態以上才能用。")));
}

function enemyPage([enemyId, percent, attackPercent]) {
  const mine = state.enemy;
  const enemy = enemies.enemies[enemyId];
  if (percent) mine.level = percent;
  mine.changeLevel = number => enemy && swap("enemy", enemyId, number);

  const left = searchPanel("enemy", {
    label: "敵人名稱", levelLabel: "倍率 %",
    places: () => enemies.search(mine.query),
    text: ([i]) => [enemies.enemies[i].name, enemies.traits(enemies.enemies[i]).join("、") || "沒有屬性"],
    same: ([i]) => i === enemyId,
    name: enemy?.name,
    open: ([i]) => swap("enemy", i, mine.level),
  });
  if (!enemy) {
    left.push(hintCard(missingText(mine.query, "輸入敵人名稱，或直接點上面的清單", "找不到這個敵人，檢查一下有沒有打錯字")));
    return make("div", {className: "columns"}, make("div", {}, left));
  }
  const stats = enemies.stats(enemyId, mine.level, attackPercent);
  const attackText = stats.attack_percent === stats.percent ? "" : `・攻擊力倍率 ${comma(stats.attack_percent)}%`;
  left.push(make("div", {className: "card"},
    make("div", {className: "head"},
      picture(enemyImage(enemyId), "picture", stats.name),
      make("div", {},
        make("h2", {}, stats.name),
        make("p", {}, `No.${enemyId + 1}・倍率 ${comma(stats.percent)}%${attackText}`))),
    statGrid(ENEMY_ROWS, stats),
    bullets(fightLines(stats))));
  return make("div", {className: "columns"}, make("div", {}, left), make("div", {className: "card"},
    block("能力", bullets(stats.abilities, "沒有特殊能力")),
    block("介紹", make("p", {}, stats.desc || "沒有介紹")),
    make("p", {className: "note"}, "關卡裡的敵人會變強，把關卡的倍率填到「倍率 %」就能看到變強後的數值。")));
}

function stagePage([stageId, starNumber]) {
  const mine = state.stage;
  const index = stageId === null || stageId === undefined ? -1 : stages.stages.findIndex(stage => stage.id === stageId);

  const left = searchPanel("stage", {
    label: "關卡名稱或地圖名稱",
    places: () => stages.search(mine.query),
    text: ([i, number]) => i === null
      ? [stages.nameOfMap(number), `${stages.data.groups[Math.floor(number / 1000)]}・${stages.mapSizes.get(number)} 關`]
      : [stages.stageName(i), stages.mapName(i)],
    same: ([i]) => i === index,
    name: stages.stages[index] && stages.stageName(index),
    open: ([i, number]) => {
      if (i === null) {
        mine.query = stages.nameOfMap(number);
        i = stages.mapStarts.get(number);
      }
      swap("stage", stages.stages[i].id, 1);
    },
  });
  if (index < 0) {
    left.push(hintCard(missingText(mine.query, "點上面的地圖，或輸入關卡、地圖名稱", "找不到這個關卡，檢查一下有沒有打錯字")));
    return make("div", {className: "columns"}, make("div", {}, left));
  }

  const stats = stages.stats(index, starNumber ?? 1);
  left.push(make("div", {className: "card"},
    make("div", {className: "head"},
      picture(enemyImage(stages.enemyOrder(index)[0]), "picture", ""),
      make("div", {},
        make("h2", {}, stats.name),
        make("p", {}, `${stats.group}・${stats.map}`),
        stats.stars.length > 1 ? make("div", {className: "choices"}, stats.stars.map(([text], i) =>
          toggle(text, i + 1 === stats.star, () => swap("stage", stats.id, i + 1)))) : null)),
    statGrid(STAGE_ROWS, stats),
    bullets([
      "獎勵：" + (stats.rewards.join("、") || "沒有"),
      "出擊限制：" + (stats.limits.join("；") || "沒有"),
      ...stats.notes,
    ])));

  const show = view => () => {
    mine.view = view;
    render();
  };
  return make("div", {className: "columns"}, make("div", {}, left), make("div", {className: "card"},
    make("div", {className: "choices"},
      toggle("出場敵人", mine.view === "lines", show("lines")),
      toggle("這關適合的角色", mine.view === "advice", show("advice"))),
    mine.view === "lines" ? lineTable(stats) : adviceTable(index, stats.star)));
}

function table(titles, rows) {
  return make("div", {className: "scroll"}, make("table", {},
    make("thead", {}, make("tr", {}, titles.map(title => make("th", {scope: "col"}, title)))),
    make("tbody", {}, rows)));
}

const who = (path, name, onclick) => make("td", {}, make("div", {className: "who"},
  picture(path, "thumb", ""), make("button", {type: "button", className: "link", onclick}, name)));
const cell = value => make("td", {className: "short"}, String(value));

function lineTable(stats) {
  return [
    table(["敵人", "倍率", "數量", "城堡體力", "出現時間", "再出現"], stats.lines.map(line =>
      make("tr", {className: line.boss || line.base ? "hot" : ""},
        who(enemyImage(line.enemy), line.name, () => go("enemy", line.enemy, line.hp, line.attack)),
        cell(line.percent), cell(line.count), cell(line.castle), cell(line.start), cell(line.wait)))),
    make("p", {className: "note"},
      "點敵人的名稱，可以看他在這一關的數值，按瀏覽器的「上一頁」就能回來。\n" +
      "倍率寫成「300%／200%」時，前面是體力，後面是攻擊力。\n" +
      "「城堡體力 99%」代表敵城剩下 99% 以下才會出現；「傷害」是對敵城造成的傷害。\n" +
      "「達標」是城堡體力或傷害到了的時候；「貓倒 30 隻」是貓咪要倒下 30 隻才會出現。"),
  ];
}

function adviceTable(index, star) {
  const mine = state.stage;
  const login = accounts.name !== null;
  const box = make("input", {
    type: "checkbox", checked: login && mine.onlyMine, disabled: !login,
    onchange: () => {
      mine.onlyMine = box.checked;
      render();
    },
  });
  const parts = [make("label", {className: "check"}, box, "只從我有的貓咪裡面挑")];
  if (!login) {
    parts.push(make("p", {}, "現在是從全部的貓裡面挑。",
      make("button", {type: "button", className: "link", onclick: () => go("mine")}, "登入並輸入你的貓咪"),
      "，就能只推薦你有的。"));
  }
  const owned = login && mine.onlyMine ? accounts.cats : null;
  if (owned && !Object.keys(owned).length) {
    parts.push(make("p", {}, "你還沒有輸入貓咪。",
      make("button", {type: "button", className: "link", onclick: () => go("mine")}, "一格一格填好你的貓咪")));
    return parts;
  }
  const rows = advisor.recommend(index, star, owned).flatMap(team => team.cats.map(cat => make("tr", {},
    who(catPath(...cat.place), cat.name, () => go("cat", cat.place[0], cat.place[1] + 1, cat.level)),
    cell(team.role), cell(cat.level), make("td", {className: "long"}, cat.reasons.join("；")))));
  parts.push(rows.length
    ? table(["角色", "工作", "等級", "推薦的原因"], rows)
    : make("p", {}, "這一關的出擊限制太嚴格，你沒有可以用的貓咪。"));
  parts.push(make("p", {className: "note"},
    "這是用屬性、能力、射程、傷害算出來的建議，沒有真的打過，不保證一定會贏。"));
  return parts;
}

function rankPage() {
  const mine = state.rank;
  const isCat = mine.who === "cat";
  const list = isCat ? CAT_STATS : ENEMY_STATS;
  const [key, high] = mine[mine.who];
  const set = changes => {
    Object.assign(mine, changes);
    render();
  };
  const group = (text, className, buttons) => make("div", {className: "group"},
    make("span", {}, text), make("div", {className}, buttons));
  const filter = (text, box) => make("label", {}, text, box);

  const level = make("input", {
    type: "number", min: 1, max: 130, value: mine.level, "data-key": "level",
    oninput: () => {
      const number = readNumber(level.value);
      if (number !== null) set({level: number});
    },
  });
  const filters = [filter("屬性", select(mine.trait, [ALL, ...ranking.traitNames[mine.who]], trait => set({trait})))];
  if (isCat) {
    filters.push(filter("稀有度", select(mine.rarity, [ALL, ...cats.data.rarities], rarity => set({rarity}))));
    filters.push(filter("等級", level));
  }

  const trait = mine.trait === ALL ? null : mine.trait;
  const rarity = mine.rarity === ALL ? null : cats.data.rarities.indexOf(mine.rarity);
  const rows = isCat ? ranking.rankCats(key, high, mine.level, rarity, trait) : ranking.rankEnemies(key, high, trait);
  const title = list.find(row => row[1] === key)[0];
  return make("div", {className: "columns"},
    make("div", {className: "card"},
      group("排誰", "two", [["貓咪", "cat"], ["敵人", "enemy"]].map(([text, name]) =>
        toggle(text, mine.who === name, () => set({who: name, trait: ALL})))),
      group("比什麼", "three", list.map(([text, name, best]) =>
        toggle(text, name === key, () => set({[mine.who]: [name, best]})))),
      group("順序", "two", [["從大到小", true], ["從小到大", false]].map(([text, order]) =>
        toggle(text, order === high, () => set({[mine.who]: [key, order]})))),
      make("div", {className: "filters"}, filters)),
    make("div", {className: "card"},
      make("h3", {}, `${isCat ? "貓咪" : "敵人"}${title}排行榜（${high ? "從大到小" : "從小到大"}）`),
      table(["名次", "名稱", title, "說明"], rows.map(row => make("tr", {className: row.rank <= 3 ? "hot" : ""},
        cell(row.rank),
        isCat ? who(catPath(...row.place), row.name, () => go("cat", row.place[0], row.place[1] + 1, mine.level))
          : who(enemyImage(row.place[0]), row.name, () => go("enemy", row.place[0], 100)),
        cell(row.text), make("td", {className: "long"}, row.info)))),
      make("p", {className: "note"}, isCat
        ? "只列出前 100 名，精靈不能自己派出來，所以不算。\n每隻貓只列一個型態，就是排在最前面的那個；等級超過上限的貓，用上限來算。"
        : "只列出前 100 名，全部用倍率 100% 來比。\n只會當敵城、或沒有出場過的敵人不算。")));
}

function minePage() {
  return accounts.name === null ? loginCard() : cellsCard();
}

function loginCard() {
  const name = make("input", {autocomplete: "username", maxLength: 20, required: true});
  const password = make("input", {type: "password", autocomplete: "current-password", required: true});
  const error = make("p", {className: "error", role: "alert"});
  const buttons = ["登入", "註冊"].map((text, i) =>
    make("button", {type: i ? "button" : "submit", className: "main", onclick: i ? () => sign("register") : null}, text));

  async function sign(action) {
    buttons.forEach(button => button.disabled = true);
    error.textContent = "";
    try {
      await accounts[action](name.value, password.value);
      state.mine.message = Object.keys(accounts.cats).length ? "" : "先初始化你的貓咪：一格一格選型態和等級，會自動存檔。";
      render();
    } catch (problem) {
      if (!(problem instanceof AccountError)) console.error(problem);
      error.textContent = problem instanceof AccountError ? problem.message : "發生錯誤，請再試一次";
    }
    buttons.forEach(button => button.disabled = false);
  }

  return make("div", {className: "card login"},
    make("h2", {}, "登入或註冊"),
    make("form", {onsubmit: event => {
      event.preventDefault();
      sign("login");
    }}, make("label", {}, "名字", name), make("label", {}, "密碼", password), make("div", {className: "two"}, buttons)),
    error,
    make("p", {className: "note"},
      "第一次使用請按「註冊」，接著就可以一格一格輸入你有的貓咪。\n\n" +
      "帳號只存在這個瀏覽器裡，不會傳到網路上。換手機或電腦時，要用「搬家代碼」把貓咪搬過去；清除瀏覽器資料，帳號也會不見。\n\n" +
      "這不是《貓咪大戰爭》的帳號。不要用你在別的地方用過的密碼，也不用打真名；忘記密碼沒有辦法找回來。"));
}

function cellsCard() {
  const mine = state.mine;
  const message = make("p", {className: "error", role: "status"}, mine.message);
  mine.message = "";
  const title = make("h2");
  const list = make("ul", {className: "cells"});
  const say = text => message.textContent = text;
  const count = () => title.textContent =
    `${accounts.name} 的貓咪：有 ${Object.keys(accounts.cats).length} 隻／全部 ${ranking.cats.length} 隻`;

  function save(catId, form, level) {
    try {
      accounts.setCat(catId, form, level);
      say("");
    } catch (problem) {
      say("沒有存檔成功：" + problem.message);
    }
    count();
  }

  function catCell(catId) {
    const cat = cats.cats[catId];
    const owned = () => accounts.cats[catId];
    const image = picture(catPath(catId, (owned()?.[0] ?? 1) - 1), "", "");
    const name = make("b");
    const item = make("li", {className: "cell"});
    const paint = () => {
      const form = owned()?.[0] ?? 0;
      item.classList.toggle("owned", form > 0);
      name.textContent = cat.forms[Math.max(form - 1, 0)].name;
      const path = IMAGES + catPath(catId, Math.max(form - 1, 0));
      if (image.src !== path) {
        image.classList.remove("broken");
        image.src = path;
      }
      level.disabled = !form;
      level.value = form ? owned()[1] : "";
    };
    const form = make("select", {
      "aria-label": cat.forms[0].name + "的型態",
      onchange: () => {
        save(catId, Number(form.value), owned()?.[1] ?? mine.level);
        paint();
      },
    }, ["沒有", ...cat.forms.map((_, i) => `第 ${i + 1} 型態`)].map((text, i) => make("option", {value: i}, text)));
    form.value = owned()?.[0] ?? 0;
    const level = make("input", {
      type: "number", min: 1, max: cat.max_level, placeholder: "等級", "aria-label": cat.forms[0].name + "的等級",
      oninput: () => {
        const number = readNumber(level.value);
        if (number === null || !owned()) return;
        mine.level = number;
        save(catId, owned()[0], number);
      },
      onblur: paint,
      onkeydown: event => {
        if (event.key === "Enter") item.nextElementSibling?.querySelector("select").focus();
      },
    });
    paint();
    item.append(image, make("div", {}, name,
      make("small", {}, `${cats.data.rarities[cat.rarity]}・上限 Lv ${cat.max_level}`)),
    make("div", {className: "set"}, form, level));
    return item;
  }

  function fill() {
    const found = mine.query.trim() ? new Set(cats.search(mine.query).map(place => place[0])) : null;
    const shown = ranking.cats.filter(catId =>
      (mine.rarity === ALL || cats.data.rarities[cats.cats[catId].rarity] === mine.rarity)
      && (!found || found.has(catId)) && (!mine.owned || catId in accounts.cats));
    list.replaceChildren(...shown.map(catCell));
    if (!shown.length) list.append(make("li", {className: "hint"}, "沒有符合的貓咪"));
  }

  const query = make("input", {type: "search", value: mine.query, oninput: () => {
    mine.query = query.value;
    fill();
  }});
  const owned = make("input", {type: "checkbox", checked: mine.owned, onchange: () => {
    mine.owned = owned.checked;
    fill();
  }});
  const button = (text, onclick) => make("button", {type: "button", onclick}, text);
  count();
  fill();
  return make("div", {className: "card"},
    make("div", {className: "bar"}, title, make("div", {className: "choices"},
      button("複製搬家代碼", copyCode), button("貼上搬家代碼", pasteCode), button("刪除帳號", deleteAccount),
      button("登出", () => {
        accounts.logout();
        render();
      }))),
    message,
    make("div", {className: "filters"},
      make("label", {}, "找貓咪", query),
      make("label", {}, "稀有度", select(mine.rarity, [ALL, ...cats.data.rarities], rarity => {
        mine.rarity = rarity;
        fill();
      })),
      make("label", {className: "check"}, owned, "只看我有的")),
    make("p", {className: "note"}, "先選第幾型態，再打等級（+ 的等級也要加進去），會自動存檔。按 Enter 可以跳到下一格。"),
    list);

  async function copyCode() {
    const code = makeCode(accounts.cats);
    try {
      await navigator.clipboard.writeText(code);
      say("已經複製！到別的手機、電腦或電腦版小工具按「貼上搬家代碼」，貓咪就會搬過去。");
    } catch {
      prompt("請自己複製這串代碼：", code);
    }
  }

  function pasteCode() {
    const code = prompt("把搬家代碼貼在這裡：");
    if (!code) return;
    try {
      const moved = readCode(code, cats.cats);
      const [oldCount, newCount] = [accounts.cats, moved].map(item => Object.keys(item).length);
      if (oldCount && !confirm(`要用代碼裡的 ${newCount} 隻貓，換掉現在的 ${oldCount} 隻嗎？`)) return;
      accounts.cats = moved;
      accounts.save();
      mine.message = `搬好了，一共 ${newCount} 隻貓`;
      render();
    } catch (problem) {
      say(problem.message);
    }
  }

  function deleteAccount() {
    if (!confirm(`要刪除「${accounts.name}」和他的貓咪嗎？刪掉就找不回來了。`)) return;
    try {
      accounts.delete();
      render();
    } catch (problem) {
      say(problem.message);
    }
  }
}

const PAGES = {
  cat: {tab: "貓咪圖鑑", draw: catPage, note: "寶物、研究力全滿，不含本能｜成本為第二章"},
  enemy: {tab: "敵人圖鑑", draw: enemyPage, note: "寶物、研究力全滿"},
  stage: {tab: "關卡圖鑑", draw: stagePage, note: "經驗值是寶物全滿的數字"},
  rank: {tab: "排行榜", draw: rankPage, note: "寶物、研究力全滿，不含本能"},
  mine: {tab: "我的貓咪", draw: minePage, note: "帳號和貓咪只存在這個瀏覽器"},
};

const lastPlace = {};

function render() {
  const [mode, values] = readPlace();
  lastPlace[mode] = location.hash || "#cat";
  document.getElementById("tabs").replaceChildren(...Object.entries(PAGES).map(([name, info]) => {
    const button = make("button", {type: "button", onclick: () => location.hash = lastPlace[name] ?? name}, info.tab);
    if (name === mode) button.setAttribute("aria-current", "page");
    return button;
  }));
  document.getElementById("footnote").textContent = `台版 ${cats.data.version}｜${PAGES[mode].note}`;
  document.title = `${PAGES[mode].tab}｜貓咪大戰爭 數值小工具`;

  const old = document.activeElement?.dataset?.key;
  const cursor = old === "query" ? document.activeElement.selectionStart : null;
  const typed = document.activeElement?.value;
  page.replaceChildren(PAGES[mode].draw(values));
  const input = old && page.querySelector(`[data-key="${old}"]`);
  if (input) {
    input.focus({preventScroll: true});
    if (cursor !== null) input.setSelectionRange(cursor, cursor);
    else if (typed) input.value = typed;
  }
}

async function start() {
  try {
    const [catData, enemyData, stageData, gachaData] = await Promise.all(
      ["cats", "enemies", "stages", "gacha"].map(async name => {
        const response = await fetch(name + ".json");
        if (!response.ok) throw new Error(`${name}.json ${response.status}`);
        return response.json();
      }));
    cats = new CatDatabase(catData);
    enemies = new EnemyDatabase(enemyData);
    stages = new StageDatabase(stageData, enemies.enemies);
    ranking = new Ranking(cats, enemies, stages);
    gacha = new GachaDatabase(gachaData);
    advisor = new Advisor(cats, enemies, stages);
    let storage, session;
    try {
      storage = window.localStorage;
      session = window.sessionStorage;
    } catch {
      storage = {getItem: () => { throw new Error("不能存檔"); }};
    }
    accounts = new Accounts(cats.cats, storage, session);
    accounts.resume();
  } catch (problem) {
    console.error(problem);
    page.replaceChildren(make("p", {className: "error"}, "資料讀取失敗，請檢查網路後重新整理。"));
    return;
  }
  window.addEventListener("hashchange", () => {
    const before = page.dataset.mode;
    render();
    const [mode] = readPlace();
    page.dataset.mode = mode;
    if (before !== mode) window.scrollTo(0, 0);
  });
  render();
  page.dataset.mode = readPlace()[0];
}

start();
