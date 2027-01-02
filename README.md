# FC Universe

A stats tracker for EA SPORTS FC career mode. It reads your FC 26 and FC 27 save files and keeps what
the game forgets: every season's stats, league tables, trophies, awards, transfers and European runs,
for every player and club, plus a scouting page. It never changes a save.

Double-click `start.bat` on Windows to run it. It needs Python 3.12+ and Node.js. To work on the pages
themselves, `start.bat --dev` shows every edit straight away.

## Credits

**The save file reader stands on someone else's work:**

- [fifa-career-save-parser](https://github.com/sammygriffiths/fifa-career-save-parser) by
  **Sammy Griffiths** worked out how the databases inside a career save are packed. The core of
  [`fbchunks.py`](backend/src/fc_universe/parser/fbchunks.py) is a Python port of it, and
  `reference_parser.js` is a copy of the original. ISC licence, below.

**Club emblems** on the club, fixtures and scouting pages:

- The lions, leopard, griffin and eagle are heraldic figures from the "Meuble héraldique" series on
  [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Meuble_héraldique_Lion.svg) (public domain).
- All the others are by the artists of [game-icons.net](https://game-icons.net)
  ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)), recoloured white.

**Data:**

- Player names: [EA SPORTS FC ratings](https://www.ea.com/games/ea-sports-fc/ratings), the public
  [EAFC26-DataHub](https://github.com/ismailoksuz/EAFC26-DataHub) and
  [FIFA23](https://huggingface.co/datasets/jsulz/FIFA23) datasets (from [SoFIFA](https://sofifa.com)),
  and [Wikidata](https://www.wikidata.org) (CC0).
- EA's name list from an older game (`old_playernames.csv`) and the numbers in `range_lows.json`, from EA's
  `fifa_ng_db-meta.xml`. Both EA files were found in
  [fc-cm-web-parser](https://github.com/GioAc96/fc-cm-web-parser) by **Giorgio Acquati**. None of its code
  is used here.
- Real-life honours and club careers: [English Wikipedia](https://en.wikipedia.org), CC BY-SA 4.0.
- Player faces and club badges are loaded from SoFIFA and FUTWIZ.
- Most trophy photos are from [TheSportsDB](https://www.thesportsdb.com), cut out by its community.

FC Universe is a fan project and is not affiliated with or endorsed by Electronic Arts.

### fifa-career-save-parser licence (ISC)

Copyright (c) 2020 Sammy Griffiths

Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is
hereby granted, provided that the above copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE
INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE
FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING
OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
