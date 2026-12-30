# Nordic bikes: all findings

41 million city bike rides in Oslo, Bergen, Trondheim, Helsinki and Tartu: what moves a city's bikes, and whether a model that knows the streets forecasts them better.

This is the long version of [the page](https://meliharik.github.io/nordic-bikes/). `report/findings.py` in [nordic-bikes](https://github.com/meliharik/nordic-bikes) writes it from the result files, so its numbers always match them.

## Four cities, one thermometer

Oslo, Bergen, Trondheim and Helsinki lie on different seas, up to twenty degrees of longitude apart, and still their temperature curves are nearly the same curve. From 15 degrees down to 5 each of them loses between 25% and 29% of its rides.

## In every city the lane wins

Take two destinations of the same size at the same distance. If cycling infrastructure runs all the way to one of them, that one gets more rides: 26% more in Trondheim, 102% more in Helsinki. In none of the five cities does the likely range touch zero.

Main roads are a messier story. They repel in Bergen and Tartu. In Oslo they come with more rides, perhaps because the direct way is a main road there.

> **What this can and cannot say**
>
> A gravity model with its own size for every origin and every destination. Distance, climb, cycling infrastructure and main roads along the most likely route compete for the rest. Cities build lanes where people already ride, so the numbers describe a pattern. They do not promise what a new lane will do.

## The same bike, five habits

Bergen commutes: a weekend day there has 47% of the rides of a workday. Oslo and Helsinki ride late. In Tartu's first summer the day climbs until the evening, and 37% of the rides took far longer than the way needed, twice as many as anywhere else.

**At a glance**

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rides | 11,045,885 | 4,630,977 | 1,546,254 | 23,874,936 | 137,047 |
| First and last year | 2019 to 2026 | 2018 to 2026 | 2018 to 2026 | 2016 to 2025 | 2019 |
| Stands in use lately | 271 | 120 | 75 | 454 | 68 |
| Rides per stand and day, last year | 12.0 | 6.2 | 10.2 | 25.1 | 63.2 |
| Median ride, minutes | 9.1 | 7.9 | 8.2 | 10.6 | 13.7 |
| Workday rides in rush hour | 47% | 53% | 42% | 41% | 31% |
| Rides that wander | 16% | 15% | 14% | 17% | 37% |
| Bikes moved by truck per 100 rides | 12 to 17 | 5 to 13 | 6 to 14 | 2 to 7 | 1 to 3 |

## The interesting part

If lanes decide where people ride, a model that knows the lanes should forecast better. That is the question of my master's thesis at the University of Tartu. The idea goes back to [a paper from 2026](https://doi.org/10.1038/s44333-026-00110-7), which adds a second graph, one of routes, to the usual graph of stations. I built a small version of it and tried it on five cities. All of it is also [a page with charts](https://meliharik.github.io/nordic-bikes/thesis/), in plain words and in technical ones.

## Two graphs of the same city

In the first graph every stand is a point. Lines connect stands that trade many bikes, lie close together or keep the same hours.

In the second graph every busy route is a point of its own. It knows its length, its climb, its bike lanes and its traffic, and it is connected to the routes that share its streets.

* **Every stand looks back.** At its last six hours, the same hour yesterday and a week ago, the weather, the calendar and what is around it.
* **Stands talk.** Each one hears from the stands it trades bikes with, from its neighbours and from those with the same rhythm.
* **Routes talk.** A route mixes the news of its two ends with its climb, lanes and traffic, listens to routes on the same streets, and reports back to both ends.
* **The habit is corrected.** The answer is a correction to what this stand usually does at this hour. That habit is itself refreshed every night.

## Training pays, the graphs hardly do

What a stand usually does at this hour already explains between 27 and 56% of the change. In the four cities with long records training pays: the networks and the boosted trees add between 4 and 25 points. In Tartu, with three weeks to learn from, no trained model beats the habit.

On top of that the graphs add next to nothing. Letting stands listen to the stands they trade bikes with moves the squared error by less than 0.4%, a second graph of the routes between them, with climbs, bike lanes and traffic, by less than 0.3%. Only the second graph in Bergen is clear of chance, and it is worth 0.2%. In Tartu they do help the network, by 3.1% and another 6.2%, but only back to where the plain habit already was.

> **How the test was set up**
>
> Departures per hour and stand, forecast 1, 3, 6 and 24 hours ahead. The last five weeks of each city are the test, the four weeks before them pick the best training step, everything earlier is for learning. In Tartu, with one month of data, the test is the last week.
>
> Every network was trained three times and the three forecasts averaged. The boosted trees see the same inputs. Ranges come from drawing whole test days again and again. The ceiling assumes that riders decide independently of each other: whatever is left after that is luck.

## The past already knows the street

I ran the same network with the street details hidden, and once more with the details of one route handed to another at random. In the four cities with long records the forecast does not notice: the error changes by less than 0.1%. In Tartu the real details help by 2.2%, but details handed out at random help almost as much (1.6%).

That does not make streets useless. A stand that has been there for a year carries its lanes and hills inside its own numbers, so there is nothing left to tell. The streets speak where there is no history: when someone chooses between two destinations, when a stand is new, and a little when it rains.

Even there the effect is small. For new stands lanes and traffic explain more of the differences, in points: 3.7 in Oslo and 0.6 in Helsinki. In the small network of Trondheim they mislead, elsewhere it could be chance. In steady rain it is clear only in Helsinki.

## I tried to prove myself wrong

A test that finds nothing may simply be blind. So before believing it I tried to break it in three ways.

I went through the rides of Bergen and erased 20% of them: in rain, a ride vanished with a chance equal to the share of its way without a bike lane. A network that has never seen a street found 85% of that rule on its own, from the last hours and the surroundings of each stand. With the street details it found 88%, and the difference could be chance.

It holds the 600 busiest routes of a city. In Trondheim they carry 43% of the rides, in Oslo only 11%. So I gave Trondheim 2,400 routes, enough for 85% of its rides. The gain moved from 0.1% to 0.2%, and chance alone could still make it.

The clearest street effect in all rides is small: in Helsinki's steady rain, stands with more lanes around keep 2.7% more riders per step. A forecast that knew this exactly would lower its squared error by 0.03%, at the upper end of the likely range by 0.07%.

## The same answer in early summer

One season can be luck, so I held the same contest again in early summer, on five weeks until the middle of June. The networks were trained from the beginning on the months before. Learning adds 5 to 9 points to the habit there. The graphs move the squared error by −0.2 to +0.8%, where plus is better, and the street details by less than 0.1%. The answer is the same.

## What the machine lives on

If it is not the streets, what is it? I trained the network without a graph again and again, and let it look at one thing more each time. One day ahead the last hours and days add 0.4 to 21.3 points to what the habit explains in the four big cities, the calendar 0.0 to 0.6, the weather 1.9 to 2.9 and the surroundings of a stand −0.2 to 0.3. Offices, shops and schools have shaped the habit of a stand long ago, so there is nothing left for them to tell.

In Tartu every new piece makes the forecast worse, from 56% down to 48%. In the weeks for learning it was never warmer than 22 degrees, and the test had days of 28 and 30. Three weeks are too short to learn what weather or a calendar does.

## The best model for Tartu has never been there

Tartu has published one month. So I let the same network learn elsewhere, on millions of rides in Oslo, Bergen, Trondheim and Helsinki, and then forecast Tartu without any training there. After three days of local rides to look at, it beats the plain rule and every network trained in Tartu.

With all 24 days before the test it explains 59% of the change, the rule 56% and the network trained in Tartu 55%. Extra training in Tartu made it worse, probably because a few weeks teach it the weather of just those weeks.

## What I take into the thesis

* **Beat a habit that learns.** A stand's usual level, refreshed every night, is a strong opponent. A model that only wins against last week's numbers has not shown much yet.
* **Hide the streets, shuffle them, plant them.** If the forecast does not get worse without them, the model was not using them. If a planted effect goes unnoticed, the test was blind.
* **Ask where history cannot answer.** New stands, new lanes and bad weather are the places where street information has a chance to matter.
* **Borrow before training.** One month of Tartu is too short to train on. A network that learned in four other cities did better there than the ones trained at home.

## How it was made

All five cities publish their rides: start, end and time, without anything about the rider. One Python package cleans them the same way and runs the same analysis on each. Weather is hourly from Open Meteo, streets and places are from OpenStreetMap, heights from open terrain tiles.

Only Tartu has published GPS tracks. In the other cities a path on the map is the route a careful cyclist would pick.

The code, the data notes and every number on these pages are [on GitHub](https://github.com/meliharik/nordic-bikes).

What to keep in mind: the forecasts are tested on five weeks in autumn and five in early summer in Norway and Finland, and on one July week in Tartu. The networks are small and were trained on a laptop sized machine. Larger ones may squeeze out more. The street features are built from map tags, and a missing tag looks like a missing lane.

## Sources

* Rides: Oslo, Bergen and Trondheim Bysykkel (NLOD 2.0), Helsinki Region Transport and City Bike Finland (CC BY 4.0), Tartu City Government (CC BY-SA 3.0). Weather: Open Meteo, CC BY 4.0. Map data: OpenStreetMap contributors, ODbL.
* The two graph idea: Behroozi and Shabanpour, [Multilevel graph neural networks for bikeshare demand modeling using station and route features](https://doi.org/10.1038/s44333-026-00110-7), npj Sustainable Mobility and Transport 3, 41 (2026). The network in this project is my own small version, not a copy of theirs.

## All the numbers

### Oslo by year

| Year | Rides | Stands | Open days | Rides per open day | Median minutes | Rush hour share | Weekend day against workday | Round trips | Rides with the usual weather | Effect of the weather |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019 | 2,210,160 | 254 | 249 | 8,876 | 8.6 | 47% | 64% | 1.7% | 2,300,000 | −3.9% |
| 2020 | 1,672,316 | 255 | 287 | 5,826 | 9.6 | 45% | 67% | 1.6% | 1,650,000 | +1.3% |
| 2021 | 1,403,122 | 262 | 361 | 3,885 | 9.4 | 46% | 70% | 1.5% | 1,385,000 | +1.3% |
| 2022 | 1,265,166 | 269 | 359 | 3,522 | 9.1 | 49% | 68% | 1.4% | 1,254,000 | +0.9% |
| 2023 | 1,108,328 | 273 | 355 | 3,119 | 9.2 | 50% | 67% | 1.4% | 1,124,000 | −1.4% |
| 2024 | 1,128,887 | 274 | 353 | 3,194 | 9.3 | 50% | 70% | 1.4% | 1,139,000 | −0.9% |
| 2025 | 1,103,780 | 272 | 357 | 3,090 | 9.3 | 50% | 62% | 1.4% | 1,082,000 | +2.0% |
| 2026 | 1,154,126 | 278 | 346 | 3,331 | 8.9 | 47% | 71% | 1.4% | 1,128,000 | +2.3% |

### Bergen by year

| Year | Rides | Stands | Open days | Rides per open day | Median minutes | Rush hour share | Weekend day against workday | Round trips | Rides with the usual weather | Effect of the weather |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2018 | 101,317 | 34 | 184 | 551 | 8.5 | 46% | 58% | 3.0% | 102,000 | −0.6% |
| 2019 | 926,939 | 89 | 361 | 2,567 | 7.8 | 45% | 64% | 2.1% | 918,000 | +1.0% |
| 2020 | 1,054,528 | 105 | 364 | 2,896 | 8.0 | 44% | 62% | 1.9% | 1,023,000 | +3.1% |
| 2021 | 647,823 | 106 | 364 | 1,780 | 8.0 | 47% | 60% | 1.3% | 635,000 | +2.0% |
| 2022 | 532,081 | 108 | 364 | 1,462 | 8.0 | 50% | 52% | 1.2% | 533,000 | −0.3% |
| 2023 | 465,441 | 123 | 364 | 1,279 | 7.8 | 51% | 54% | 1.5% | 473,000 | −1.6% |
| 2024 | 400,223 | 123 | 365 | 1,096 | 7.7 | 52% | 49% | 1.6% | 406,000 | −1.3% |
| 2025 | 298,821 | 112 | 361 | 828 | 7.9 | 53% | 51% | 1.9% | 294,000 | +1.8% |
| 2026 | 203,804 | 108 | 305 | 668 | 7.8 | 53% | 47% | 1.9% | 213,000 | −4.3% |

### Trondheim by year

| Year | Rides | Stands | Open days | Rides per open day | Median minutes | Rush hour share | Weekend day against workday | Round trips | Rides with the usual weather | Effect of the weather |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2018 | 101,377 | 52 | 197 | 515 | 7.5 | 42% | 72% | 3.0% | 102,000 | −0.1% |
| 2019 | 353,322 | 57 | 233 | 1,516 | 7.8 | 43% | 72% | 2.0% | 355,000 | −0.4% |
| 2020 | 136,660 | 64 | 188 | 727 | 8.4 | 44% | 67% | 1.7% | 133,000 | +2.6% |
| 2021 | 136,240 | 68 | 233 | 585 | 8.4 | 46% | 67% | 1.8% | 136,000 | 0.0% |
| 2022 | 148,067 | 69 | 249 | 594 | 8.4 | 47% | 64% | 1.9% | 149,000 | −0.8% |
| 2023 | 136,467 | 73 | 242 | 563 | 8.6 | 48% | 70% | 2.0% | 140,000 | −2.5% |
| 2024 | 181,845 | 71 | 245 | 742 | 8.6 | 44% | 78% | 2.6% | 174,000 | +4.8% |
| 2025 | 155,483 | 72 | 245 | 635 | 8.4 | 44% | 77% | 2.3% | 154,000 | +1.1% |
| 2026 | 196,793 | 78 | 247 | 797 | 8.1 | 42% | 76% | 2.3% | 196,000 | +0.6% |

### Helsinki by year

| Year | Rides | Stands | Open days | Rides per open day | Median minutes | Rush hour share | Weekend day against workday | Round trips | Rides with the usual weather | Effect of the weather |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2016 | 367,275 | 46 | 183 | 2,007 | 9.3 | 43% | 66% | 3.2% | 363,000 | +1.2% |
| 2017 | 1,508,638 | 145 | 177 | 8,523 | 10.6 | 43% | 81% | 2.2% | 1,628,000 | −7.3% |
| 2018 | 2,964,886 | 257 | 212 | 13,985 | 10.1 | 43% | 80% | 2.0% | 2,811,000 | +5.5% |
| 2019 | 3,611,363 | 349 | 214 | 16,876 | 9.6 | 43% | 76% | 1.9% | 3,622,000 | −0.3% |
| 2020 | 2,958,178 | 352 | 223 | 13,265 | 11.2 | 38% | 89% | 2.3% | 2,968,000 | −0.3% |
| 2021 | 2,734,224 | 453 | 214 | 12,777 | 10.9 | 37% | 88% | 2.2% | 2,714,000 | +0.7% |
| 2022 | 2,380,137 | 454 | 214 | 11,122 | 10.4 | 40% | 81% | 2.0% | 2,395,000 | −0.6% |
| 2023 | 2,452,365 | 453 | 214 | 11,460 | 10.3 | 40% | 78% | 2.0% | 2,436,000 | +0.7% |
| 2024 | 2,479,515 | 452 | 214 | 11,586 | 11.3 | 41% | 78% | 3.1% | 2,361,000 | +5.0% |
| 2025 | 2,418,355 | 451 | 214 | 11,301 | 11.5 | 41% | 81% | 3.2% | 2,429,000 | −0.4% |

### Tartu by year

| Year | Rides | Stands | Open days | Rides per open day | Median minutes | Rush hour share | Weekend day against workday | Round trips |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019 | 137,047 | 70 | 31 | 4,421 | 13.7 | 31% | 84% | 11.2% |

### Rides at each temperature, compared with 15 °C

|  | Oslo | Bergen | Trondheim | Helsinki |
| --- | ---: | ---: | ---: | ---: |
| −5 °C | −43% | −58% |  |  |
| 0 °C | −33% | −40% | −44% | −46% |
| 5 °C | −26% | −25% | −26% | −29% |
| 10 °C | −16% | −11% | −15% | −16% |
| 15 °C | 0% | 0% | 0% | 0% |
| 20 °C | +13% | +13% | +10% | +14% |
| 24 °C | +18% |  | +18% | +21% |

### Change of rides in a rainy hour

|  | Oslo, light | Oslo, steady | Oslo, heavy | Bergen, light | Bergen, steady | Bergen, heavy | Trondheim, light | Trondheim, steady | Trondheim, heavy | Helsinki, light | Helsinki, steady | Helsinki, heavy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| workday 7 to 9 | −17% | −37% | −44% | −19% | −27% | −33% | −12% | −25% | −36% | −20% | −40% | −43% |
| workday 10 to 14 | −19% | −48% | −54% | −25% | −40% | −51% | −22% | −37% | −49% | −18% | −45% | −54% |
| workday 15 to 18 | −19% | −43% | −53% | −20% | −34% | −46% | −16% | −29% | −40% | −21% | −44% | −48% |
| workday 19 to 23 | −29% | −41% | −52% | −31% | −42% | −53% | −24% | −39% | −44% | −31% | −49% | −53% |
| weekend 11 to 18 | −24% | −47% | −53% | −26% | −47% | −52% | −27% | −44% | −44% | −22% | −48% | −58% |

### Holidays, against a normal day of the same weekday, season and weather

|  | Oslo | Bergen | Trondheim | Helsinki |
| --- | ---: | ---: | ---: | ---: |
| Ascension Day | −36% | −39% | −31% | −17% |
| Christmas Day |  | −81% |  |  |
| Christmas Eve |  | −82% |  |  |
| Constitution Day | −57% | −38% |  |  |
| Easter Monday | −31% | −51% | −51% | −26% |
| Easter Sunday | +3% | −5% | −18% | −14% |
| Good Friday | −45% | −57% | −48% | −21% |
| Labor Day | −21% | −23% | +2% |  |
| Maundy Thursday | −54% | −63% | −58% |  |
| May Day |  |  |  | −8% |
| Midsummer Day |  |  |  | −35% |
| Midsummer Eve |  |  |  | −44% |
| New Year's Day |  | −77% |  |  |
| New Year's Eve |  | −36% |  |  |
| Pentecost | +1% | +3% | +3% | +9% |
| Pentecost Monday | −26% | −43% | −21% |  |
| Second Day of Christmas |  | −58% |  |  |

### What the way between two stands does to the number of rides

With the 95 percent range.

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cycling infrastructure all the way | +48% (+40% to +56%) | +43% (+17% to +76%) | +26% (+11% to +42%) | +102% (+75% to +133%) | +35% (+23% to +47%) |
| Main road all the way | +17% (+8% to +27%) | −31% (−44% to −14%) | −15% (−30% to +4%) | −34% (−58% to +6%) | −90% (−94% to −81%) |
| Ten metres more of climbing and descending | −5% (−6% to −5%) | −7% (−9% to −6%) | −10% (−12% to −9%) | −5% (−6% to −4%) | −7% (−8% to −5%) |

### Hills, trucks, wandering, surroundings

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balance lost per ten metres of height, points | 4.7 | 8.0 | 5.1 | 2.1 | 0.0 |
| Bikes moved by truck per 100 rides, at least | 11.6 | 4.6 | 5.5 | 2.2 | 0.8 |
| and at most | 16.6 | 13.2 | 14.2 | 6.9 | 2.9 |
| Rides that wander | 16% | 15% | 14% | 17% | 37% |
| Station demand explained by surroundings | 32% | 44% | 9% | 75% | 19% |

### Oslo: what surrounds the busy stands

Change in rides for one typical step up in each feature.

|  | Effect | 95 percent range |
| --- | ---: | ---: |
| Shops | +19% | +9% to +40% |
| Distance from the centre | −13% | −22% to −7% |
| Height above sea | −11% | −19% to −4% |
| Cinemas, theatres, libraries | +9% | +2% to +18% |
| Other stations within 500 m | −8% | −21% to 0% |
| Cafes and restaurants | +8% | −4% to +22% |
| Parks | +7% | +1% to +14% |
| Tram stops | −7% | −13% to 0% |
| Sports halls and gyms | +6% | 0% to +12% |
| Offices | −5% | −14% to +1% |
| Bars and clubs | −5% | −17% to +3% |
| Beaches and marinas | +4% | −2% to +10% |

### Bergen: what surrounds the busy stands

Change in rides for one typical step up in each feature.

|  | Effect | 95 percent range |
| --- | ---: | ---: |
| Height above sea | −19% | −30% to −12% |
| Beaches and marinas | +19% | +10% to +33% |
| Cafes and restaurants | +12% | +4% to +34% |
| Offices | +10% | −2% to +21% |
| Train or metro stop | +10% | 0% to +27% |
| Parks | −7% | −15% to 0% |
| Distance to water | −7% | −14% to +1% |
| Sports halls and gyms | +6% | −2% to +17% |
| University buildings | −5% | −15% to +2% |
| Shops | +5% | −9% to +12% |
| Bars and clubs | +4% | −5% to +21% |
| Other stations within 500 m | +4% | −7% to +18% |

### Trondheim: what surrounds the busy stands

Change in rides for one typical step up in each feature.

|  | Effect | 95 percent range |
| --- | ---: | ---: |
| Distance to water | −7% | −16% to −2% |
| Offices | −5% | −20% to −1% |
| Height above sea | −5% | −13% to +4% |
| Cinemas, theatres, libraries | +5% | −2% to +24% |
| Other stations within 500 m | +5% | −1% to +23% |
| Cafes and restaurants | +4% | +1% to +30% |
| Parks | +4% | −3% to +18% |
| Tram stops | +4% | −2% to +13% |
| Schools | −3% | −15% to +1% |
| Homes, counted by floors | +3% | −6% to +16% |
| University buildings | −3% | −11% to +4% |
| Sports halls and gyms | +2% | −4% to +12% |

### Helsinki: what surrounds the busy stands

Change in rides for one typical step up in each feature.

|  | Effect | 95 percent range |
| --- | ---: | ---: |
| Distance from the centre | −39% | −44% to −36% |
| Cafes and restaurants | +22% | +12% to +36% |
| Height above sea | −22% | −26% to −16% |
| Shops | +19% | +9% to +29% |
| Train or metro stop | +10% | +4% to +17% |
| Sports halls and gyms | +10% | +4% to +14% |
| Beaches and marinas | +8% | +3% to +13% |
| Other stations within 500 m | −7% | −12% to −2% |
| Cinemas, theatres, libraries | +7% | −1% to +16% |
| Schools | +7% | +2% to +12% |
| Hotels and sights | −7% | −12% to 0% |
| Offices | +7% | −1% to +14% |

### Tartu: what surrounds the busy stands

Change in rides for one typical step up in each feature.

|  | Effect | 95 percent range |
| --- | ---: | ---: |
| Shops | +9% | +2% to +22% |
| Cafes and restaurants | +7% | +4% to +52% |
| Height above sea | −6% | −18% to +1% |
| Offices | +6% | −2% to +29% |
| Homes, counted by floors | +6% | −1% to +23% |
| Sports halls and gyms | +3% | −7% to +12% |
| Distance from the centre | −3% | −10% to +7% |
| University buildings | −2% | −12% to +9% |
| Hotels and sights | −2% | −29% to +1% |
| Train or metro stop | +2% | −2% to +3% |
| Distance to water | +1% | −6% to +21% |
| Other stations within 500 m | −1% | −14% to +5% |

### Where is this bike going?

Right at the first guess / among the first five.

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| random guess | 0.4% / 1.9% | 1.0% / 5.1% | 1.3% / 6.7% | 0.2% / 1.1% | 1.4% / 7.2% |
| most popular station | 1.6% / 6.8% | 3.3% / 14.0% | 3.7% / 12.4% | 2.1% / 7.0% | 5.7% / 18.1% |
| habit of the origin | 4.0% / 13.9% | 9.0% / 29.1% | 6.7% / 24.1% | 11.3% / 29.0% | 10.5% / 31.4% |
| habit at this moment | 5.3% / 16.7% | 12.4% / 35.1% | 7.8% / 26.2% | 12.5% / 31.8% | 11.0% / 32.3% |
| habit, updated nightly | 5.8% / 18.2% | 12.8% / 36.9% | 8.8% / 28.5% | 12.9% / 32.8% | 11.0% / 32.5% |
| habit and network | 6.0% / 18.6% | 13.8% / 38.0% | 9.2% / 29.4% | 12.8% / 32.8% | 11.0% / 32.9% |
| test rides | 271,262 | 38,749 | 70,369 | 509,106 | 30,735 |

### How long will the ride take? Typical miss in minutes

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| one speed for everybody | 1.77 | 1.39 | 1.82 | 1.79 | 4.85 |
| usual time of the pair | 1.53 | 1.11 | 1.63 | 1.59 | 4.67 |
| boosted trees | 1.40 | 0.98 | 1.53 | 1.41 | 4.84 |

### How many bikes will leave each stand? Explained change

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| same hour last week | −13.9% | −26.4% | −32.3% | 20.2% | 6.1% |
| usual level | 37.5% | 32.0% | 27.3% | 38.2% | 56.3% |
| usual level, scaled by the last day | 41.0% | 32.2% | 27.9% | 58.9% | 57.0% |
| boosted trees | 45.8% | 36.2% | 31.5% | 62.7% | 52.8% |
| network, no graph | 45.5% | 36.0% | 31.5% | 62.7% | 50.8% |
| station graph | 45.4% | 36.2% | 31.7% | 62.8% | 52.3% |
| station and route graph | 45.4% | 36.3% | 31.8% | 62.7% | 55.3% |
| two graphs, streets hidden | 45.4% | 36.3% | 31.8% | 62.8% | 54.3% |
| two graphs, streets shuffled | 45.4% | 36.3% | 31.8% | 62.7% | 55.0% |
| ceiling | 58.1% | 44.1% | 46.9% | 70.5% | 77.0% |

Both graphs, by how far ahead:

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 hour | 46.5% | 37.5% | 33.5% | 63.9% | 57.3% |
| 3 hours | 45.2% | 36.3% | 31.8% | 63.0% | 54.9% |
| 6 hours | 45.1% | 36.0% | 31.2% | 62.1% | 55.0% |
| 24 hours | 44.6% | 35.5% | 30.5% | 61.9% | 53.8% |

Reduction of the squared error, with the 95 percent range from drawing whole test days again:

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| station graph, against network, no graph | −0.24% (−0.62% to +0.15%) | +0.21% (−0.02% to +0.44%) | +0.30% (−0.14% to +0.72%) | +0.15% (−0.32% to +0.61%) | +3.07% (+2.27% to +3.96%) |
| station and route graph, against station graph | −0.03% (−0.11% to +0.04%) | +0.23% (+0.01% to +0.46%) | +0.09% (−0.18% to +0.40%) | −0.05% (−0.15% to +0.05%) | +6.18% (+1.11% to +10.64%) |
| station and route graph, against network, no graph | −0.27% (−0.64% to +0.10%) | +0.44% (+0.18% to +0.73%) | +0.40% (+0.08% to +0.71%) | +0.10% (−0.37% to +0.55%) | +9.06% (+4.13% to +13.32%) |
| station and route graph, against two graphs, streets hidden | 0.00% (0.00% to +0.01%) | +0.01% (0.00% to +0.01%) | −0.01% (−0.02% to 0.00%) | −0.01% (−0.02% to 0.00%) | +2.19% (+0.41% to +3.86%) |
| station and route graph, against two graphs, streets shuffled | 0.00% (−0.01% to +0.01%) | 0.00% (0.00% to +0.01%) | −0.01% (−0.02% to 0.00%) | 0.00% (−0.01% to 0.00%) | +0.63% (−0.04% to +1.38%) |
| station and route graph, against boosted trees | −0.87% (−1.64% to −0.14%) | +0.26% (−0.20% to +0.72%) | +0.44% (−0.11% to +0.99%) | +0.16% (−0.47% to +0.82%) | +5.20% (−5.61% to +16.41%) |
| boosted trees, against usual level | +13.34% (+7.81% to +19.75%) | +6.16% (+3.30% to +9.53%) | +5.67% (+3.74% to +7.84%) | +39.63% (+32.10% to +47.03%) | −7.87% (−17.16% to +0.32%) |

### The same contest in early summer: explained change

Five weeks until the middle of June, Oslo until 2026-06-14, Bergen until 2026-06-14, Trondheim until 2026-06-14, Helsinki until 2025-06-15.

|  | Oslo | Bergen | Trondheim | Helsinki |
| --- | ---: | ---: | ---: | ---: |
| same hour last week | −17.0% | −31.8% | −62.9% | 38.1% |
| usual level | 33.0% | 29.9% | 14.3% | 57.2% |
| usual level, scaled by the last day | 34.9% | 28.7% | 14.8% | 60.6% |
| boosted trees | 41.3% | 35.3% | 20.6% | 66.2% |
| network, no graph | 41.7% | 35.1% | 20.9% | 66.3% |
| station graph | 41.7% | 35.4% | 21.3% | 66.6% |
| station and route graph | 41.8% | 35.3% | 21.2% | 66.6% |
| two graphs, streets hidden | 41.8% | 35.3% | 21.2% | 66.6% |
| ceiling | 59.2% | 47.7% | 45.0% | 80.2% |

Reduction of the squared error in early summer, with the 95 percent range from drawing whole test days again:

|  | Oslo | Bergen | Trondheim | Helsinki |
| --- | ---: | ---: | ---: | ---: |
| station graph, against network, no graph | 0.00% (−0.47% to +0.44%) | +0.49% (+0.20% to +0.78%) | +0.52% (+0.20% to +0.84%) | +0.85% (−0.16% to +1.77%) |
| station and route graph, against station graph | +0.18% (+0.06% to +0.30%) | −0.11% (−0.31% to +0.07%) | −0.15% (−0.37% to +0.04%) | +0.03% (−0.24% to +0.29%) |
| station and route graph, against network, no graph | +0.18% (−0.27% to +0.59%) | +0.38% (+0.06% to +0.66%) | +0.36% (+0.01% to +0.71%) | +0.88% (+0.05% to +1.62%) |
| station and route graph, against two graphs, streets hidden | 0.00% (0.00% to 0.00%) | +0.01% (0.00% to +0.01%) | 0.00% (−0.01% to +0.02%) | −0.01% (−0.03% to 0.00%) |
| station and route graph, against boosted trees | +0.85% (−0.26% to +1.85%) | +0.12% (−0.46% to +0.68%) | +0.82% (+0.14% to +1.58%) | +1.14% (−1.29% to +2.96%) |
| boosted trees, against usual level | +12.32% (+8.89% to +15.70%) | +7.66% (+3.90% to +12.56%) | +7.35% (+5.17% to +9.69%) | +20.96% (+17.04% to +24.82%) |

### What each piece of knowledge adds, one day ahead

Points of explained change on top of the line before. In brackets the 95 percent range of the squared error that it removes.

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| the habit alone explains | 37.5% | 32.0% | 27.3% | 38.2% | 56.3% |
| the last hours and days | +3.7 (+3.1% to +9.1%) | +0.4 (−2.5% to +3.7%) | +0.6 (−1.1% to +2.6%) | +21.3 (+28.6% to +39.6%) | −1.6 (−13.0% to +3.3%) |
| the calendar | +0.6 (+0.4% to +1.6%) | 0.0 (−0.6% to +0.5%) | +0.2 (−0.7% to +1.3%) | +0.5 (+0.6% to +1.9%) | −0.8 (−6.0% to +2.2%) |
| the weather | +2.9 (+1.7% to +9.8%) | +2.9 (+2.3% to +6.6%) | +1.9 (+1.2% to +4.3%) | +1.9 (+1.2% to +9.6%) | −4.5 (−23.2% to +1.9%) |
| what is around | 0.0 (−0.4% to +0.5%) | −0.2 (−0.5% to 0.0%) | +0.3 (0.0% to +0.8%) | 0.0 (−0.2% to +0.1%) | −0.9 (−7.2% to +3.8%) |

### How well can a stand without a past be guessed?

Explained difference between stands the model has never seen, as one kind of knowledge after another is added.

|  | Oslo | Bergen | Trondheim | Helsinki | Tartu |
| --- | ---: | ---: | ---: | ---: | ---: |
| place in the city | 22.5% | 28.6% | 16.0% | 61.5% | 18.5% |
| what is around | 34.0% | 43.1% | 22.3% | 75.6% | 33.9% |
| the streets | 37.6% | 43.6% | 19.3% | 76.2% | 34.9% |
| the streets, shuffled | 33.3% | 42.8% | 21.4% | 75.4% | 34.4% |
| added by the streets, points | +3.7 (+1.0 to +6.4) | +0.5 (−2.4 to +3.4) | −3.0 (−5.9 to −0.4) | +0.6 (0.0 to +1.1) | +1.1 (−1.2 to +3.3) |

### Tartu with a borrowed network

Explained change in the last week of July, by days of local history. All networks use both graphs.

| Days | Usual level | Trained in Tartu | Trained elsewhere | Elsewhere, then tuned |
| --- | ---: | ---: | ---: | ---: |
| 1 | 28.1% | below zero | 25.1% | below zero |
| 2 | 45.0% | below zero | 26.8% | below zero |
| 3 | 47.3% | 51.6% | 55.3% | 33.1% |
| 7 | 51.8% | 51.9% | 58.0% | 55.3% |
| 14 | 54.7% | 54.4% | 58.9% | 57.4% |
| 24 | 56.3% | 54.7% | 59.4% | 58.5% |

Squared error saved by the network trained elsewhere, with the 95 percent range from drawing the seven test days again:

| Days | Against the usual level | Against the network trained in Tartu |
| --- | ---: | ---: |
| 3 | +15.2% (+5.9% to +26.1%) | +7.6% (+0.5% to +16.0%) |
| 7 | +12.7% (+3.0% to +24.8%) | +12.6% (+5.0% to +20.6%) |
| 14 | +9.3% (−0.4% to +19.8%) | +9.9% (+2.3% to +17.4%) |
| 24 | +7.2% (+1.6% to +14.1%) | +10.4% (+1.5% to +18.0%) |

### A planted effect in Bergen

20.1% of the rides erased. Share of the rule that each forecast found, with the 95 percent margin:

|  |  |
| --- | ---: |
| usual level | 17% ± 4 |
| two graphs, streets hidden | 85% ± 4 |
| station and route graph | 88% ± 4 |

### A larger second graph in Trondheim

2,400 routes carry 85% of the rides. Reduction of the squared error:

|  |  |
| --- | ---: |
| second graph against the first alone | +0.21% (−0.05% to +0.49%) |
| street details shown against hidden | +0.01% (0.00% to +0.01%) |

### The worth of the clearest street effect

In steady rain a stand in Helsinki keeps 2.7% more riders for every step more of cycling infrastructure around it (0.8 to 4.5%). A forecast that knew it exactly would lower its squared error by 0.027%, at the upper end of the range by 0.073%.
