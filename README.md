# Nordic bikes

[![City bikes of Tartu, Helsinki, Oslo, Bergen and Trondheim side by side](docs/cover.jpg)](https://meliharik.github.io/nordic-bikes/)

41 million city bike rides in Oslo, Bergen, Trondheim, Helsinki and Tartu, cleaned the same way and asked the same questions. And one experiment for my master's thesis: does a model that knows the streets forecast bike demand better?

**[Open the page](https://meliharik.github.io/nordic-bikes/)**, go straight to [the page about the thesis](https://meliharik.github.io/nordic-bikes/thesis/) in plain or technical words, or read [all findings with the numbers behind them](FINDINGS.md).

| Project | Page | Rides |
| --- | --- | ---: |
| [norway-bike-analysis](https://github.com/meliharik/norway-bike-analysis) | [Norway](https://meliharik.github.io/norway-bike-analysis/), with [Oslo](https://meliharik.github.io/norway-bike-analysis/oslo/), [Bergen](https://meliharik.github.io/norway-bike-analysis/bergen/) and [Trondheim](https://meliharik.github.io/norway-bike-analysis/trondheim/) | 17.2 million |
| [helsinki-bike-analysis](https://github.com/meliharik/helsinki-bike-analysis) | [Helsinki](https://meliharik.github.io/helsinki-bike-analysis/) | 23.9 million |
| [tartu-bike-analysis](https://github.com/meliharik/tartu-bike-analysis) | [Tartu](https://meliharik.github.io/tartu-bike-analysis/) | 137 thousand |

This repository holds what they share, and the comparison of all five cities.

| Folder | Content |
| --- | --- |
| `bikelab/` | The Python package that runs the same analysis on every city |
| `context/` | Weather, streets, heights and places of the five cities |
| `results/` | Every number of the comparison as JSON |
| `report/` | Writes `FINDINGS.md` from the results, for all four projects |
| `site/` | [Makes the pages](site), for all four projects |
| `docs/` | The page, served by GitHub Pages, with the table behind every chart in `docs/data` |

## What came out

* **Four cities, one thermometer.** From 15 degrees down to 5, Oslo, Bergen, Trondheim and Helsinki each lose between 25 and 29 percent of their rides.
* **A good year can be a dry one.** With the weather that is usual for its weeks, no year in Norway moves by more than 5 percent, but some stories change: Oslo's best year since 2022 loses its lead, and Trondheim's jump of 2024 shrinks from 33 to 24 percent.
* **In every city the lane wins.** At the same distance, a route with cycling infrastructure all the way draws between 26 percent (Trondheim) and 102 percent (Helsinki) more rides than one without. In none of the five cities does the range touch zero.
* **The past already knows the street.** For stands with a history the two graphs hardly matter. In Oslo, Bergen, Trondheim and Helsinki, in autumn and again in early summer, the graph of stands changes the squared error by −0.2 to +0.8 percent and the graph of routes by −0.2 to +0.2, where plus is better. Hiding the street details changes it by 0.01 percent at most. Streets decide where people ride, not how tomorrow differs from today.
* **I tried to break that result.** I erased 20 percent of Bergen's rides by a rule that only streets explain. A network that has never seen a street found 85 percent of the rule on its own, with the street details it was 88. The clearest street effect in real rides, lanes in Helsinki's rain, would lower a forecast's error by 0.03 percent if it were known exactly.
* **What the machine lives on.** One day ahead, how the last days went adds 0.4 (Bergen) to 21.3 points (Helsinki, where the season ends during the test) to the habit of a stand, and the weather 1.9 to 2.9. Offices, shops and schools nearby add next to nothing, because they have shaped the habit long ago.
* **Where streets do help.** Cover up a stand and guess from its surroundings how busy it is. In Oslo its streets explain 3.7 points more of the differences, in Helsinki 0.6. In the other three cities it could be chance or worse.
* **The best model for Tartu has never been there.** One month is too short to train on: no network trained in Tartu beats the plain habit of a stand. A network trained on the four other cities does. With 24 days of local rides to look at it explains 59 percent of the change, the habit 56, the network trained in Tartu 55.

## The two graph experiment

The idea goes back to [Behroozi and Shabanpour (2026)](https://doi.org/10.1038/s44333-026-00110-7): next to the usual graph of stations, a second graph whose points are routes, each with its length, climb, bike lanes and traffic. The network here is my own small version of it, not a copy.

| Share of the change explained | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same hour last week | −13.9% | −26.4% | −32.3% | 20.2% | 6.1% |
| Usual level, refreshed every night | 37.5% | 32.0% | 27.3% | 38.2% | 56.3% |
| Usual level, scaled by the last day | 41.0% | 32.2% | 27.9% | 58.9% | 57.0% |
| Boosted trees | 45.8% | 36.2% | 31.5% | 62.7% | 52.8% |
| Network without a graph | 45.5% | 36.0% | 31.5% | 62.7% | 50.8% |
| Network with the graph of stands | 45.4% | 36.2% | 31.7% | 62.8% | 52.3% |
| Network with both graphs | 45.4% | 36.3% | 31.8% | 62.7% | 55.3% |
| Both graphs, street details hidden | 45.4% | 36.3% | 31.8% | 62.8% | 54.3% |
| Both graphs, street details shuffled | 45.4% | 36.3% | 31.8% | 62.7% | 55.0% |
| Ceiling | 58.1% | 44.1% | 46.9% | 70.5% | 77.0% |

What is in the comparison:

* **Usual level**: what a stand does at this hour of the week, refreshed every night. Multiplied by how busy the last day was, it is a stronger opponent than it looks, above all in Helsinki, where the season ends during the test.
* **Boosted trees** with the same inputs as the networks.
* **Three networks**: without a graph, with the graph of stands, with both graphs. Each is trained three times.
* **Two placebos**: the street details hidden, and the details of one route handed to another at random.
* **A ceiling**: the best possible score if riders decide independently of each other.

Everything is scored on the last five weeks of each city (the last week in Tartu), 1, 3, 6 and 24 hours ahead, and this table is the average of the four. The same contest on five weeks in early summer gives the same answer, [its table is in the findings](FINDINGS.md#the-same-contest-in-early-summer-explained-change). The pages show the forecast made one day before, which is a little harder. Ranges come from drawing whole test days again and again.

## The package

| Module | Question |
| --- | --- |
| `sources`, `trips` | Download the official files, clean them, one format for every city |
| `context`, `streets`, `places`, `prepare` | Weather, daylight, holidays, heights, the street graph, what is around a stand |
| `describe`, `weather_model`, `flows`, `pipeline` | When, where and why: the standard set for every city |
| `stories`, `crowds`, `eta`, `newcomers`, `extras` | Football nights, strikes, price rules, sudden crowds, ride times, stands without a past |
| `destination` | Where is this bike going? |
| `plan`, `twograph`, `forecast` | How many bikes will leave each stand? One graph, two graphs, placebos, two seasons, the worth of each input, borrowing a city |
| `doubts` | Three attempts to break the result: a planted effect, a larger second graph, the worth of the real effect |
| `exposure` | One real day of rides as lines for the moving map |
| `run` | All of it, step by step |

Trondheim is the city to start with: 1.5 million rides, a few minutes for everything except the forecast. This takes it from the published files to its page, in one file that opens in any browser:

```bash
git clone https://github.com/meliharik/nordic-bikes && cd nordic-bikes
pip install -e ".[learn,pages]"

python -m bikelab.sources norway data
python -m bikelab.run trondheim --data data --context context --out results
python site/make/city.py trondheim --data data --context context --results results

cd site && npm ci && node build.mjs trondheim --one trondheim.html
```

The comparison needs the results of all five cities (they are in `results/`) and five experiments that are not part of a city's own set:

```bash
python -m bikelab.forecast transfer --data data --context context --out results
python -m bikelab.forecast spring oslo bergen trondheim helsinki --data data --context context --out results
python -m bikelab.doubts planted bergen --data data --context context --out results
python -m bikelab.doubts reach trondheim --data data --context context --out results
python -m bikelab.doubts worth helsinki --data data --context context --out results
```

How the numbers become pages is written in [site](site). Helsinki needs 8 GB of memory. Tests run with `pytest`.

## Which method answers what

| Question | Method |
| --- | --- |
| Temperature, rain over a day, holidays | Poisson regression with smooth curves and an own level for every half month |
| An hour of rain | Every rainy hour against dry hours at the same time of the week nearby |
| A year with the usual weather | The same Poisson model, checked on whole months |
| What a hill costs | The same two stands in both directions |
| Distance, lanes, main roads, hills | Gravity model with an own size for every origin and every destination |
| What kind of stand is this? | K means on the hourly rhythm |
| Why is this stand busy? | Ridge regression on its surroundings, scored on stands it has not seen |
| Which rides wander? | A mixture of two bell curves on real against expected time |
| Sudden crowds, new neighbours, strikes | Each hour or stand against its own past and against stands further away |
| GPS to streets, Tartu | Cheapest connection through the streets near the points |
| Which streets, Tartu | Learned street prices, boosted trees that choose among ten paths, a turn by turn model |
| Where to, while riding, Tartu | A small neural network on the path so far |
| Where to, at the start | Tables of habit, then a neural network with an own description of every stand |
| How long | Boosted trees |
| How many bikes, hour by hour | Boosted trees and neural networks without a graph, with one, with two |
| A stand without a past | Ridge regression and random trees on hidden stands |
| How sure is that? | Whole days drawn again and again, placebos, a planted effect |

## What to keep in mind

* Only Tartu has published GPS. In the other cities a path on the map is the route a careful cyclist would pick between two stands.
* Street features come from map tags. A missing tag looks like a missing lane.
* Cities build lanes where people already ride. The numbers about lanes describe a pattern, they do not promise what a new lane will do.
* The networks are small and were trained on two processor cores. Larger ones may squeeze out more.
* The raw rides are not in this repository. `bikelab.sources` reads them from the official addresses.

## Data and licences

Rides: Oslo, Bergen and Trondheim Bysykkel (NLOD 2.0), Helsinki Region Transport and City Bike Finland (CC BY 4.0), Tartu City Government (CC BY-SA 3.0). Weather: [Open Meteo](https://open-meteo.com), CC BY 4.0. Map data: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL; the files in `context/` stay under that licence. Typefaces: Finlandica and Schibsted Grotesk, SIL Open Font License.

Photos: twelve photographers on Unsplash and ten on Wikimedia Commons, [every one with name and licence](site/photos/README.md).

The code is under the MIT licence. It does not cover the photos, and what is made from the rides of Tartu keeps the licence of that data.
