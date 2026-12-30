# Drive Atlas

Eight Grafana dashboards that show how an electric car is driven, charged and parked, from the data that you log at home.

> This project is an unofficial community tool and is not affiliated with, endorsed by, or supported by the official TeslaMate project.

![Command Center](docs/images/command.png)

All pictures on this page show invented demo data.

## What it is

A data logger records your car in a PostgreSQL database. Drive Atlas reads that database and answers questions such as:

- How much battery capacity is left, and how sure is that number?
- What do cold weather, speed and hills cost?
- What do I pay for charging, and how much energy is lost on the way?
- How much does the car use while it is parked, and why?
- Which records are missing, and which numbers does that change?

The dashboards only read. They write nothing to the database. The SQL is written for this project; no panel is copied from the dashboards that come with the logger ("stock dashboards" below). You can use both sets side by side.

## Dashboards

| Dashboard | What it shows | Picture |
|---|---|---|
| Command Center | State now, activity against the usual, a list of checks, last drives and charges | [view](docs/images/command.png) |
| Battery Health | Usable capacity from charges, trend, confidence, three methods side by side | [view](docs/images/battery.png) |
| Efficiency Lab | Cost of cold, heat, speed and climb, trip calculator, unusual drives | [view](docs/images/efficiency.png) |
| Charging and Cost | Energy, cost, loss, places, fast charging curve, comparison with fuel | [view](docs/images/charging.png) |
| Standby Loss | Energy used while parked, by state, temperature, place and week | [view](docs/images/standby.png) |
| Driving Patterns | When, where and how you drive, frequent routes, speed and power | [view](docs/images/driving.png) |
| Travel and Records | Map, this year against last year, records, cities | [view](docs/images/travel.png) |
| Data Quality | Missing drives, charges, costs and addresses, and their effect | [view](docs/images/quality.png) |

<details>
<summary>More pictures</summary>

**Battery Health**

![Battery Health](docs/images/battery.png)

**Efficiency Lab**

![Efficiency Lab](docs/images/efficiency.png)

**Travel and Records** (map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright))

![Travel and Records](docs/images/travel.png)

</details>

## Requirements

- A PostgreSQL database with the schema of the data logger that is named in the notice at the top. Drive Atlas does not log data itself.
- Grafana with a PostgreSQL data source for that database. If you use the Grafana that comes with the logger, you have this already.

Tested with the demo data:

| Part | Version |
|---|---|
| Logger database schema | 4.6.0 (last migration 20261208120000) |
| Grafana | 13.3.4 and 13.4.1 |
| PostgreSQL | 19.0 |

Other versions can work, but were not tested. An older logger has other tables and columns, so update it first.

## Install

Download this repository: **Code > Download ZIP**, or `git clone`.

### Import in Grafana

1. Sign in to Grafana with a user who can edit dashboards.
2. Open **Dashboards**, then **New > Import**.
3. Upload one file from the `dashboards` folder and select **Import**.
4. Repeat this for the other files. Import all eight, because they link to each other.
5. Open **Command Center**.

Do not change the uid during the import. The links use it.

### Provisioning

For a Grafana in Docker, mount the dashboards and one provider file:

```yaml
services:
  grafana:
    volumes:
      - ./drive-atlas/dashboards:/drive-atlas:ro
      - ./drive-atlas.yml:/etc/grafana/provisioning/dashboards/drive-atlas.yml:ro
```

`drive-atlas.yml`:

```yaml
apiVersion: 1

providers:
  - name: drive-atlas
    folder: Drive Atlas
    type: file
    options:
      path: /drive-atlas
```

Then create the container again: `docker compose up -d`.

### Data source

The dashboards have no fixed data source. They use the variable **Data source**, which you find at the top left of each page. If you have more than one PostgreSQL data source, select the one with the car data. The links between the pages keep your choice.

The units (km or miles, °C or °F, bar or psi) and the range type come from the settings of the logger.

### Update

Read the [changelog](CHANGELOG.md), then import the new files again and confirm that you want to replace the old ones. With provisioning, replace the files. Changes that you made in a dashboard are lost, so save your own version under a new name and uid.

## How the numbers are made

Each panel has an information icon with a short explanation. The main points:

- **Capacity** is the energy added in a charge divided by the change of the battery level. The level is a whole number, so one charge is not exact. Only charges above a minimum size count, outliers are removed, and the page shows a trend and how sure it is.
- **Energy of a drive** is not measured. It comes from the fall of the rated range and the energy per unit of rated range, which is found from your charges.
- **The efficiency model** is an estimate: a regression on your own drives with temperature, speed, climb and distance. It has a typical error for each drive, which depends on the car and is shown on the page. Wind, rain, tyre type, load and Sentry Mode are not in the data.
- **Cost** uses the recorded cost. If it is missing, the page uses the usual price of your own paid charges, or a price that you enter, and shows this part as estimated.
- **Comparison with fuel** uses example values for fuel use and fuel price. Enter your own at the top of the page.

## Known limits

- The logger stores no currency. You can enter a symbol in **Currency**.
- A new installation has few charges and drives. Battery Health and Efficiency Lab need some weeks of data.
- The stock dashboards must be in the same Grafana for the links to details of a drive or charge.
- The trip calculator starts with example values that suit km and °C. Change them if you use miles or °F.
- Wide tables scroll sideways on a phone.
- The texts are in English only.

## Performance

The default time range is one year. Some panels read the full history or many position records. With the demo database (two cars, 800 days, about 540,000 positions) every query took less than 0.3 seconds on a desktop computer. A small home server with years of data is slower. If a page is slow, select a shorter time range. Only Command Center refreshes by itself.

## Privacy

- The dashboards send no data to this project.
- The map in Travel and Records loads its background from OpenStreetMap. Your browser asks for the map tiles of the area that you look at, so that server can see roughly where it is.
- Drives, places and home address are private. Hide them before you share a screenshot, and do not put your Grafana on the public internet without access control.

## Try the demo

The demo starts PostgreSQL and Grafana with two invented cars. You need Docker with Compose. No car, account or password is needed.

```bash
docker compose -f demo/compose.yml up -d --wait grafana
```

Open <http://127.0.0.1:13900/dashboards>. Set `DEMO_PORT` to use another port. Remove everything with:

```bash
docker compose -f demo/compose.yml down --volumes
```

The image of the logger runs once, without internet access, only to create the empty tables. `demo/generate.py` then writes the data with a fixed random seed. The places are public places; the drives, charges and prices are invented. The routes are drawn curves and do not follow real roads. The links to the stock dashboards and to the logger do not work in the demo.

## Work on the dashboards

| Command | What it does |
|---|---|
| `python3 scripts/check.py` | Looks for private data, broken JSON, wrong links and fixed data sources |
| `python3 scripts/test_check.py` | Tests the check with broken copies |
| `python3 scripts/export.py FOLDER` | Copies exported `drive-atlas-*.json` files here and removes data of your server |
| `node demo/screenshots.mjs` | Opens all pages of the running demo, reports errors and empty panels, saves pictures |
| `bash scripts/refresh.sh FOLDER` | All of the above in a new demo |

The scripts need Python 3.11 or newer and nothing else. The pictures need Node.js and Playwright: `npm install playwright && npx playwright install chromium`.

You can put words that must never be published, such as the name of your car, in `scripts/private-words.txt`, one on each line. Git ignores this file, and the check looks for the words.

## Report a problem

Open an issue in this repository and include:

- the dashboard and the panel
- what you see and what you expected
- the versions of Grafana, PostgreSQL and the logger
- the error text: open the panel menu, then **Inspect > Query** or **Inspect > Error**

Remove addresses, coordinates, the VIN and the car name first. It helps a lot if you can show the problem with the demo data.

Please do not report problems with Drive Atlas to the project that makes the logger.

## Licence

[MIT](LICENSE). Drive Atlas is not affiliated with Tesla, Inc. or Grafana Labs. Their names are trademarks of their owners.
