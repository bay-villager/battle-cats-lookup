# 貓咪大戰爭 數值小工具

輸入貓咪名稱，馬上顯示體力、攻擊力、DPS、射程、速度、擊退、成本、攻擊頻率、再生產、圖片、屬性、能力、本能和超本能。

## 使用方法

1. 安裝 [Python](https://www.python.org/downloads/)（只支援 Windows）
2. 在這個資料夾執行 `python -m pip install -r requirements.txt`，只要做一次
3. 點兩下 `啟動小工具.bat`
4. 輸入名稱，打一部分也可以，例如「坦克」

| 按鍵 | 功能 |
| --- | --- |
| ↑ ↓ | 選上一隻、下一隻 |
| Esc | 清空輸入框 |

按視窗的 X 會縮到右下角的貓咪圖示。左鍵點圖示可以叫出或藏起視窗，按右鍵選「結束」才會真的關掉。

## 數值怎麼算

- 寶物和研究力全滿，不含本能、聯組、玉珠
- 本能只列出效果，「3→30」代表 1 級是 3，最高級是 30
- 本能強化原本的能力時，顯示的是加起來的結果
- 成本是第二章的價格
- 台版還沒出的貓只有日文名稱

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `main.pyw` | 畫面 |
| `tray.py` | 右下角的小圖示 |
| `cat_data.py` | 搜尋和計算 |
| `cat_images.py` | 下載和讀取圖片，直接執行會下載全部的圖片 |
| `cats.json` | 貓咪資料 |
| `images` | 下載好的圖片，沒網路也能看 |
| `update_data.py` | 遊戲改版後執行，更新 `cats.json` |
| `test_cat_data.py` | 測試，執行 `python -m unittest` |

## 資料來源

資料來自 [battlecatsinfo](https://github.com/battlecatsinfo/battlecatsinfo.github.io)（MIT 授權，見 `DATA_LICENSE.txt`），圖片來自 [battlecatsinfo/img](https://github.com/battlecatsinfo/img)。

這是玩家自己做的工具，不是官方作品。《貓咪大戰爭》的版權屬於 PONOS。
