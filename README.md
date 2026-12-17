# Pokémon Doubles Meta Tracker 2026 📊

**Real-time VGC 2026 metagame tracker** with automatic hourly updates.

## 🌐 Live Demo
[View the 2026 Meta Tracker](https://dracadonix.github.io/Pokemon-Doubles-Meta-Tracker/)

## ✨ Features
- 🔄 **Auto-updates hourly** with latest 2026 data
- 📱 **Mobile responsive** design
- 🔍 **Search any Pokémon** from the 2026 meta
- 📈 **Visual usage bars** and trends
- 💡 **Click for details** on any Pokémon
- 🆕 **2026 Paradox Pokémon support**

## 🎮 Current Meta (VGC 2026)
- **Regulation:** H
- **Format:** VGC 2026 Doubles
- **Top Threats:** Flutter Mane, Iron Hands, Raging Bolt, Gouging Fire
- **New Additions:** Terapagos, Walking Wake, Iron Crown

## 🚀 How It Works
1. Every hour a GitHub Action runs `scripts/update_meta.py`, which finds the newest month on [smogon.com/stats](https://www.smogon.com/stats/) and the newest Pokémon Champions VGC format in it (e.g. `gen9championsvgc2026regmb`)
2. Usage percentages are saved to `meta_data.json` (only committed when the numbers change)
3. GitHub Pages serves the website, which loads `meta_data.json` for live usage, tiers and the current regulation
4. If the file is missing, the site falls back to its built-in estimates

The same run also calls `scripts/update_news.py`, which reads VGC news feeds (Victory Road and r/VGC, plus Champions/VGC stories from Bulbanews, PokéBeach and Google News) into `news.json` for the site's News tab.

Run the updates locally with `python3 scripts/update_meta.py` and `python3 scripts/update_news.py`.

## 🛠️ Setup
1. Fork this repository
2. Enable GitHub Pages (Settings → Pages → main branch)
3. Watch it auto-update with 2026 data!

## 📊 Data Source
- Smogon University VGC 2026 Doubles stats
- Regulation H usage statistics
- Updated hourly via automated workflow

## 🎯 Commands (web interface)
- Click "Top 10/20/50" to change view
- Search for any 2026 Pokémon
- Click any Pokémon for detailed stats

---

**No installation needed! Track the 2026 VGC meta in real-time!** 🎉
