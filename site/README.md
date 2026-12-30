# The pages

Everything that makes the pages of all five cities, from the words to the finished files.

| Folder | Content |
| --- | --- |
| `pages/` | The words, one file for each page. Every number is a name in double braces, `{{helsinki.strike1}}` is a number of another page. `notes.html` has the data and the method behind every drawing, `next.json` the cities of the last screen |
| `data/` | What the pages draw, the numbers behind the names (`*.facts.json`), and a folder of tables for each page |
| `make/` | Makes `data/` from the rides and the results of the study: `city.py` for one city, `compare.py` for several and for the thesis, both with `machine.py` for everything about the forecasts. Tartu has GPS and [a script of its own](https://github.com/meliharik/tartu-bike-analysis/blob/main/analysis/page.py) |
| `photos/` | The photos, who took them, and which part of each has to be seen |
| `src/` | The code: `stage.js` is the map, `chart.js` the charts, `passage.js` the ways from a photo into the data, `scenes/` one part for every screen |

```bash
npm ci                                                 # Node 22 or newer
node build.mjs hub ../docs                             # a whole site, ready for GitHub Pages
node build.mjs norway ../../norway-bike-analysis/docs  # Norway, Oslo, Bergen and Trondheim
node build.mjs tartu --one tartu.html                  # one page in one file that opens anywhere
```

The build stops when a page asks for a number that does not exist, for a screen that nobody has drawn, or when a drawing has no note or no table.

`python check.py hub=../docs` walks through the finished pages like a visitor, on several window sizes, on phones and without motion, and `python cover.py hub=../docs` takes the pictures for link previews. Both need `pip install playwright` and `playwright install chromium`.

## Two explanations

A paragraph with the class `plain` and one with the class `tech` in the same screen explain it twice, and the build puts a switch above them. The choice of a reader holds for all pages, and an address with `?technical` opens a page in technical words.

## From a photo into the data

Each photo has its own way into the screen after it. The name stands in the page as `data-way`.

| Name | What happens |
| --- | --- |
| `columns` | The photo is cut into strips, and every strip becomes a column of the chart. On the last screen it becomes the photo of a city |
| `dots` | The photo falls into pieces, and every piece becomes a stand. Three whole photos become the point where three lines begin |
| `streets` | The photo drains away until it is left only in the streets of the map |
| `tunnel` | Straight ahead through the photo and out on the other side |
| `lights` | Only the lights of the photo stay, and they fly to the stands |
