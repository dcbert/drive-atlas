#!/usr/bin/env python3
"""Write invented driving data as CSV files. Nothing here comes from a real car."""

import argparse
import csv
import math
import os
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
STEP = 10

# key: name, latitude, longitude, elevation, road, number, postcode, city, country
PLACES = {
    "home": ("Olympiapark", 48.1755, 11.5518, 515, "Spiridon-Louis-Ring", "21", "80809", "München", "Deutschland"),
    "work": ("Deutsches Museum", 48.1299, 11.5834, 512, "Museumsinsel", "1", "80538", "München", "Deutschland"),
    "market": ("Viktualienmarkt", 48.1351, 11.5763, 519, "Viktualienmarkt", "3", "80331", "München", "Deutschland"),
    "zoo": ("Tierpark Hellabrunn", 48.0974, 11.5548, 528, "Tierparkstraße", "30", "81543", "München", "Deutschland"),
    "arena": ("Allianz Arena", 48.2188, 11.6247, 496, "Werner-Heisenberg-Allee", "25", "80939", "München", "Deutschland"),
    "palace": ("Schloss Nymphenburg", 48.1583, 11.5036, 520, "Schloß Nymphenburg", "1", "80638", "München", "Deutschland"),
    "lake": ("Schloss Starnberg", 48.0003, 11.3417, 610, "Schloßbergstraße", "12", "82319", "Starnberg", "Deutschland"),
    "airport": ("Flughafen München", 48.3538, 11.7861, 448, "Nordallee", "25", "85356", "München", "Deutschland"),
    "ski": ("Olympia-Skistadion", 47.4797, 11.1181, 745, "Karl-und-Martin-Neuner-Platz", "1", "82467", "Garmisch-Partenkirchen", "Deutschland"),
    "castle": ("Schloss Neuschwanstein", 47.5576, 10.7498, 820, "Neuschwansteinstraße", "20", "87645", "Schwangau", "Deutschland"),
    "salzburg": ("Schloss Mirabell", 47.8060, 13.0420, 425, "Mirabellplatz", "4", "5020", "Salzburg", "Österreich"),
    "innsbruck": ("Hofburg", 47.2687, 11.3944, 575, "Rennweg", "1", "6020", "Innsbruck", "Österreich"),
    "nuremberg": ("Kaiserburg", 49.4578, 11.0758, 350, "Burg", "17", "90403", "Nürnberg", "Deutschland"),
    "ulm": ("Ulmer Münster", 48.3985, 9.9926, 478, "Münsterplatz", "21", "89073", "Ulm", "Deutschland"),
    "stuttgart": ("Neues Schloss", 48.7782, 9.1817, 247, "Schlossplatz", "4", "70173", "Stuttgart", "Deutschland"),
    "dc_south": ("Schnellladepark Irschenberg", 47.8281, 11.9172, 730, "Wendling", "14", "83737", "Irschenberg", "Deutschland"),
    "dc_west": ("Schnellladepark Zusmarshausen", 48.4037, 10.5940, 470, "Am Innovationspark", "1", "86441", "Zusmarshausen", "Deutschland"),
    "dc_north": ("Schnellladepark Greding", 49.0452, 11.3492, 390, "An der Autobahn", "2", "91171", "Greding", "Deutschland"),
}
ERRANDS = ["market", "zoo", "arena", "palace", "lake", "airport"]
TRIPS = {
    "ski": None, "castle": None, "salzburg": "dc_south", "innsbruck": "dc_south",
    "nuremberg": "dc_north", "ulm": "dc_west", "stuttgart": "dc_west",
}
GEOFENCES = {"home": 1, "work": 2, "dc_south": 3}

COLUMNS = {
    "car_settings": "id lfp_battery usable_kwh_new",
    "cars": "id eid vid model efficiency vin name trim_badging settings_id exterior_color wheel_type display_priority marketing_name inserted_at updated_at",
    "geofences": "id name latitude longitude radius cost_per_unit inserted_at updated_at",
    "addresses": "id display_name latitude longitude name house_number road city postcode country inserted_at updated_at",
    "positions": "id date latitude longitude speed power odometer ideal_battery_range_km rated_battery_range_km est_battery_range_km battery_level usable_battery_level outside_temp inside_temp elevation is_climate_on driver_temp_setting passenger_temp_setting fan_status tpms_pressure_fl tpms_pressure_fr tpms_pressure_rl tpms_pressure_rr car_id drive_id",
    "drives": "id start_date end_date outside_temp_avg inside_temp_avg speed_max power_max power_min start_ideal_range_km end_ideal_range_km start_rated_range_km end_rated_range_km start_km end_km distance duration_min car_id start_address_id end_address_id start_geofence_id end_geofence_id start_position_id end_position_id ascent descent",
    "charging_processes": "id start_date end_date charge_energy_added charge_energy_used cost start_ideal_range_km end_ideal_range_km start_rated_range_km end_rated_range_km start_battery_level end_battery_level duration_min outside_temp_avg car_id position_id address_id geofence_id",
    "charges": "id date battery_level usable_battery_level charge_energy_added charger_actual_current charger_phases charger_pilot_current charger_power charger_voltage fast_charger_present fast_charger_type conn_charge_cable ideal_battery_range_km rated_battery_range_km outside_temp battery_heater_on charging_process_id",
    "states": "id state start_date end_date car_id",
    "updates": "id start_date end_date version car_id",
}


class Tables:
    def __init__(self, out):
        self.files, self.writers, self.ids = [], {}, {}
        for table, columns in COLUMNS.items():
            f = open(out / f"{table}.csv", "w", newline="", encoding="utf-8")
            self.files.append(f)
            self.writers[table] = csv.DictWriter(f, columns.split(), restval="")
            self.writers[table].writeheader()

    def add(self, table, **row):
        if "id" not in row:
            row["id"] = self.next_id(table)
        self.writers[table].writerow(row)
        return row["id"]

    def next_id(self, table):
        self.ids[table] = self.ids.get(table, 0) + 1
        return self.ids[table]

    def close(self):
        for f in self.files:
            f.close()


def ts(t):
    return t.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def distance_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[2], b[1], b[2]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


class Car:
    def __init__(self, db, rng, weather, car_id, spec, start, end):
        self.db, self.rng, self.weather, self.id, self.spec, self.end = db, rng, weather, car_id, spec, end
        self.t = start
        self.odo = spec["odometer"]
        self.start_odo = self.odo
        self.place = "home"
        self.kwh = spec["kwh"] * 0.7
        self.cabin = 20.0
        self.state = None
        self.set_state("online")

    @property
    def capacity(self):
        km = self.odo - self.start_odo
        return self.spec["kwh"] * (1 - 0.018 * (1 - math.exp(-km / 6000)) - km * 0.9e-6)

    @property
    def level(self):
        return max(0, min(100, round(self.kwh / self.capacity * 100)))

    @property
    def rated(self):
        return round(self.kwh / self.spec["efficiency"], 2)

    def range_columns(self):
        return {"rated_battery_range_km": self.rated, "ideal_battery_range_km": round(self.rated * 1.04, 2)}

    def set_state(self, state):
        if self.state and self.state[0] == state:
            return
        self.close_state()
        self.state = (state, self.t)

    def close_state(self):
        if self.state and self.t > self.state[1]:
            self.db.add("states", state=self.state[0], start_date=ts(self.state[1]), end_date=ts(self.t), car_id=self.id)

    def position(self, lat, lon, elevation, speed=None, power=0, drive_id=None, climate=False, full=True):
        temp = self.weather(self.t)
        row = {}
        if full:
            base = 2.95 + (temp - 15) * 0.011
            leak = 0.35 * max(0, 1 - abs((self.end - self.t).days - 60) / 25) if self.id == 1 else 0
            row = self.range_columns() | {
                "est_battery_range_km": round(self.rated * 0.88, 2), "battery_level": self.level,
                "usable_battery_level": max(0, self.level - (1 if temp < 2 else 0)),
                "outside_temp": round(temp * 2) / 2, "inside_temp": round(self.cabin, 1), "is_climate_on": climate,
                "driver_temp_setting": 21.0, "passenger_temp_setting": 21.0, "fan_status": 3 if climate else 0,
                "tpms_pressure_fl": round(base, 1), "tpms_pressure_fr": round(base + 0.02, 1),
                "tpms_pressure_rl": round(base - leak, 1), "tpms_pressure_rr": round(base + 0.03, 1),
            }
        return self.db.add(
            "positions", date=ts(self.t), latitude=f"{lat:.6f}", longitude=f"{lon:.6f}",
            speed="" if speed is None else round(speed), power=round(power), odometer=round(self.odo, 3),
            elevation=round(elevation), car_id=self.id, drive_id=drive_id or "", **row)

    def park_until(self, until, sentry=False, precondition=False):
        until = min(until, self.end)
        if until <= self.t:
            return
        place = PLACES[self.place]
        awake = until if sentry else min(until, self.t + timedelta(minutes=self.rng.uniform(12, 22)))
        wake = until - timedelta(minutes=14) if precondition and until - awake > timedelta(hours=1) else until
        offline = self.rng.random() < 0.05
        self.set_state("online")
        while self.t < until:
            if awake <= self.t < wake:
                self.set_state("offline" if offline else "asleep")
                hours = (wake - self.t).total_seconds() / 3600
                self.kwh -= hours * self.rng.uniform(0.006, 0.016)
                self.cabin = self.weather(wake) + 2
                self.t = wake
                continue
            self.set_state("online")
            climate = precondition and self.t >= wake
            power = 2.4 if climate else (0.21 if sentry else 0.16)
            self.cabin += ((21 if climate else self.weather(self.t) + 3) - self.cabin) * 0.15
            self.position(place[1], place[2], place[3], power=power if climate else 0, climate=climate)
            step = min(timedelta(minutes=2), until - self.t)
            self.kwh -= power * step.total_seconds() / 3600
            self.t += step
        self.kwh = max(self.kwh, self.capacity * 0.01)

    def drive(self, target, record=True, closed=True, address=True):
        if self.t >= self.end:
            return
        a, b = PLACES[self.place], PLACES[target]
        total = distance_km(a, b) * 1.22
        start = self.t
        drive_id = self.db.next_id("drives") if record else None
        before = (self.odo, self.rated)
        bend = 0.09 * math.sin(a[1] * 977 + b[2] * 613)
        phase = (a[1] + b[1]) * 100
        cruise = self.rng.uniform(112, 134) if total > 25 else 62
        congestion = 0.72 if start.astimezone(TZ).hour in (7, 8, 16, 17, 18) and start.astimezone(TZ).weekday() < 5 else 1
        done, v, elevation, ascent, descent = 0.0, 0.0, a[3], 0.0, 0.0
        first = last = None
        speeds, powers, temps, cabins = [], [], [], []
        stop_left, step_no = 0, 0
        while done < total and self.t < self.end:
            edge = min(done, total - done)
            limit = 44 if edge < 4 else (78 if edge < 9 and total > 25 else cruise)
            if stop_left:
                stop_left -= 1
                want = 0
            else:
                want = limit * congestion * (self.rng.uniform(0.55, 1.2) if limit < 70 else self.rng.uniform(0.84, 1.06))
                if limit < 70 and self.rng.random() < 0.13:
                    stop_left = self.rng.randint(1, 5)
            v0, v = v, max(0.0, v + (want - v) * (0.65 if want < v else 0.55))
            ms = (v + v0) / 2 / 3.6
            move = min(ms * STEP / 1000, total - done)
            done += move
            x = done / total
            waves = math.sin(math.pi * x) * (14 * math.sin(x * total / 3.1 + phase) + min(total, 60) * 1.6 * math.sin(x * total / 13 + phase))
            old, elevation = elevation, a[3] + (b[3] - a[3]) * x + waves
            climb = elevation - old
            ascent += max(climb, 0)
            descent += max(-climb, 0)
            temp = self.weather(self.t)
            density = 1.2 * (1 + (15 - temp) * 0.0035)
            force = 1900 * 9.81 * 0.0098 * (1 + max(0, 20 - temp) * 0.006) + 0.5 * density * 0.52 * ms * ms
            kinetic = 0.5 * 1900 * ((v / 3.6) ** 2 - (v0 / 3.6) ** 2) / STEP
            wheel = (force * ms + 1900 * 9.81 * climb / STEP + kinetic) / 1000
            minutes = (self.t - start).total_seconds() / 60
            hvac = 0.35 + max(0, 17 - temp) * (0.17 if minutes < 12 else 0.075) + max(0, temp - 23) * 0.11
            power = max(-65, min(210, wheel / 0.88 if wheel > 0 else wheel * 0.72)) + hvac
            self.kwh = max(self.kwh - power * STEP / 3600, 0.5)
            self.odo += move
            self.cabin += (21 - self.cabin) * 0.05
            offset = math.sin(math.pi * x) * bend + math.sin(x * math.pi * 5) * 0.012
            lat = a[1] + (b[1] - a[1]) * x - (b[2] - a[2]) * offset * 0.67
            lon = a[2] + (b[2] - a[2]) * x + (b[1] - a[1]) * offset * 1.5
            if record:
                pid = self.position(lat, lon, elevation, v, power, drive_id, True, full=step_no % 2 == 0 or done >= total)
                first, last = first or pid, pid
            speeds.append(v), powers.append(power), temps.append(temp), cabins.append(self.cabin)
            step_no += 1
            self.t += timedelta(seconds=STEP)
        origin, self.place = self.place, target
        closed = closed and done >= total
        if not record:
            return
        keys = list(PLACES)
        row = {
            "id": drive_id, "start_date": ts(start), "car_id": self.id, "start_position_id": first,
            "start_address_id": keys.index(origin) + 1, "start_geofence_id": GEOFENCES.get(origin, ""),
        }
        if closed:
            row |= {
                "end_date": ts(self.t), "outside_temp_avg": round(sum(temps) / len(temps), 1),
                "inside_temp_avg": round(sum(cabins) / len(cabins), 1), "speed_max": round(max(speeds)),
                "power_max": round(max(powers) * 1.25), "power_min": round(min(powers) * 1.2),
                "start_rated_range_km": before[1], "end_rated_range_km": self.rated,
                "start_ideal_range_km": round(before[1] * 1.04, 2), "end_ideal_range_km": round(self.rated * 1.04, 2),
                "start_km": round(before[0], 3), "end_km": round(self.odo, 3), "distance": round(self.odo - before[0], 3),
                "duration_min": round((self.t - start).total_seconds() / 60), "end_position_id": last,
                "end_address_id": keys.index(target) + 1 if address else "", "end_geofence_id": GEOFENCES.get(target, ""),
                "ascent": round(ascent), "descent": round(descent),
            }
        self.db.add("drives", **row)

    def charge(self, target, dc=False, ac_kw=11, price=None, record=True, closed=True):
        if self.t >= self.end:
            return
        self.set_state("online")
        place, start, step = PLACES[self.place], self.t, 30 if dc else 120
        goal, phases = self.capacity * target, 3 if ac_kw > 7 else 1
        pid = self.position(place[1], place[2], place[3]) if record else None
        cp = self.db.next_id("charging_processes") if record else None
        level0, range0, added, temps = self.level, self.rated, 0.0, []
        peak = self.spec["dc_kw"] * self.rng.uniform(0.78, 1)
        while self.kwh < goal and self.t < self.end:
            temp = self.weather(self.t)
            temps.append(temp)
            soc = self.kwh / self.capacity
            if dc:
                warm = min(1, 0.55 + (self.t - start).total_seconds() / 1500 + max(0, temp) * 0.02)
                power = peak * min(1, (soc + 0.12) * 5) * (1 if soc < 0.3 else max(0.16, 1 - (soc - 0.3) * 1.35)) * warm
            else:
                power = ac_kw if soc < 0.97 else min(ac_kw, 5)
            energy = power * (1 if dc else 0.91 if ac_kw > 7 else 0.87) * step / 3600
            self.kwh += energy
            added += energy
            self.t += timedelta(seconds=step)
            if record:
                self.db.add(
                    "charges", date=ts(self.t), battery_level=self.level, usable_battery_level=self.level,
                    charge_energy_added=round(added, 2), charger_power=round(power), charging_process_id=cp,
                    charger_actual_current=0 if dc else round(power / 0.23 / phases), charger_phases="" if dc else phases,
                    charger_pilot_current=0 if dc else round(ac_kw / 0.23 / phases), charger_voltage=round(355 + soc * 45) if dc else self.rng.randint(227, 234),
                    fast_charger_present=dc, fast_charger_type="CCS" if dc else "", conn_charge_cable="CCS" if dc else "IEC",
                    outside_temp=round(temp * 2) / 2, battery_heater_on=dc and temp < 5, **self.range_columns())
        if not record or not temps:
            return
        key = list(PLACES).index(self.place) + 1
        used = added * (self.rng.uniform(1.03, 1.06) if dc else self.rng.uniform(1.09, 1.13) + (0.05 if ac_kw < 7 else 0))
        measured = added * self.rng.gauss(1, 0.008)
        row = {"id": cp, "start_date": ts(start), "car_id": self.id, "position_id": pid, "address_id": key,
               "geofence_id": GEOFENCES.get(self.place, ""), "start_battery_level": level0,
               "start_rated_range_km": range0, "start_ideal_range_km": round(range0 * 1.04, 2)}
        if closed and self.t < self.end:
            row |= {"end_date": ts(self.t), "end_battery_level": self.level, "end_rated_range_km": self.rated,
                    "end_ideal_range_km": round(self.rated * 1.04, 2), "charge_energy_added": round(measured, 2),
                    "charge_energy_used": round(used, 2), "cost": "" if price is None else round(used * price, 2),
                    "duration_min": round((self.t - start).total_seconds() / 60),
                    "outside_temp_avg": round(sum(temps) / len(temps), 1)}
        self.db.add("charging_processes", **row)

    def empty_charge(self):
        if self.t >= self.end:
            return
        place, key = PLACES[self.place], list(PLACES).index(self.place) + 1
        pid = self.position(place[1], place[2], place[3])
        self.db.add("charging_processes", start_date=ts(self.t), end_date=ts(self.t + timedelta(minutes=1)), car_id=self.id,
                    position_id=pid, address_id=key, geofence_id=GEOFENCES.get(self.place, ""), charge_energy_added=0,
                    charge_energy_used=0, start_battery_level=self.level, end_battery_level=self.level, duration_min=1,
                    start_rated_range_km=self.rated, end_rated_range_km=self.rated,
                    start_ideal_range_km=round(self.rated * 1.04, 2), end_ideal_range_km=round(self.rated * 1.04, 2))
        self.t += timedelta(minutes=2)

    def finish(self):
        state, begin = self.state
        self.db.add("states", state=state, start_date=ts(begin), car_id=self.id)


def make_weather(rng, start, end):
    days, value = {}, 0.0
    day = start.date() - timedelta(days=1)
    while day <= end.date() + timedelta(days=1):
        value = value * 0.75 + rng.gauss(0, 2.4)
        season = 10.5 * math.sin((day.timetuple().tm_yday - 111) / 365.25 * 2 * math.pi)
        days[day] = 9.5 + season + value
        day += timedelta(days=1)

    def weather(t):
        local = t.astimezone(TZ)
        hour = local.hour + local.minute / 60
        low, high = days[local.date()], days[local.date() + timedelta(days=1)]
        return low + (high - low) * hour / 24 + 4 * math.sin((hour - 9) / 24 * 2 * math.pi)

    return weather


def live(car, rng, start, end):
    spec = car.spec
    day, last = start.astimezone(TZ).date(), end.astimezone(TZ).date()
    once = {key: set(spec[key]) for key in ("missed_charge", "open_charge", "missed_drive", "open_drive", "no_address", "empty_charge")}

    def at(hour, spread=0.3):
        base = datetime(day.year, day.month, day.day, tzinfo=TZ)
        return (base + timedelta(hours=hour + rng.gauss(0, spread))).astimezone(UTC)

    def due(key):
        """True once for every value in the list: the first time that fewer days than this are left."""
        for value in sorted(once[key], reverse=True):
            if (last - day).days <= value:
                once[key].remove(value)
                return True
        return False

    def home_charge():
        want = 1.0 if (spec["lfp"] and day.weekday() == 6) or rng.random() < 0.05 else 0.8
        if car.kwh / car.capacity < (0.9 if want == 1.0 else rng.uniform(0.42, 0.62)):
            car.park_until(at(22.6, 0.4))
            missing = due("missed_charge")
            car.charge(want, price=None if rng.random() < 0.06 else 0.31, record=not missing, closed=missing or not due("open_charge"))

    def go(target, **kw):
        car.set_state("online")
        car.drive(target, **kw)

    def trip(target, back_hour):
        via = TRIPS[target]
        for stop, final in ((target, False), ("home", True)):
            if final:
                car.park_until(at(back_hour), sentry=rng.random() < 0.5)
            need = distance_km(PLACES[car.place], PLACES[stop]) * 1.22 * 0.215 + car.capacity * 0.12
            if via and (car.kwh < need or rng.random() < 0.3):
                go(via)
                car.park_until(car.t + timedelta(minutes=2))
                car.charge(rng.uniform(0.72, 0.84), dc=True, price=None if rng.random() < 0.08 else rng.choice([0.45, 0.52, 0.59]))
                car.park_until(car.t + timedelta(minutes=3))
            go(stop)

    while car.t < end:
        weekday = day.weekday()
        cold = car.weather(at(7, 0)) < 6
        if (last - day).days % 34 == spec["update_day"]:
            car.park_until(at(3, 0.2))
            begin = car.t
            car.park_until(begin + timedelta(minutes=27), sentry=True)
            week = day - timedelta(days=16)
            iso = week.isocalendar()
            car.db.add("updates", start_date=ts(begin), end_date=ts(car.t), car_id=car.id,
                       version=f"{iso.year}.{iso.week}.{rng.randint(1, 9)} {rng.getrandbits(48):012x}")
        if weekday < 5 and rng.random() < spec["commute"]:
            car.park_until(at(7.6), precondition=cold and rng.random() < 0.7)
            go("work", closed=not due("open_drive"), address=not due("no_address"), record=not due("missed_drive"))
            if rng.random() < 0.07 and car.kwh / car.capacity < 0.7:
                car.park_until(car.t + timedelta(minutes=4))
                car.charge(min(0.85, car.kwh / car.capacity + 0.3), ac_kw=3.7, price=0.28)
            car.park_until(at(17.2, 0.5), sentry=rng.random() < 0.25)
            if rng.random() < 0.25:
                go("market")
                car.park_until(car.t + timedelta(minutes=rng.uniform(15, 50)))
            go("home")
            home_charge()
        elif rng.random() < spec["errand"]:
            car.park_until(at(10.4, 0.8), precondition=cold and rng.random() < 0.3)
            if weekday >= 5 and rng.random() < spec["trip"]:
                trip(rng.choice(list(TRIPS)), 16.8)
            else:
                go(rng.choice(ERRANDS))
                car.park_until(car.t + timedelta(minutes=rng.uniform(40, 170)), sentry=rng.random() < 0.3)
                go("home")
            home_charge()
        if car.place == "home" and due("empty_charge"):
            car.empty_charge()
        day += timedelta(days=1)
        car.park_until(at(0.5, 0.1))
    car.finish()


SPECS = [
    {"name": "Demo Car", "model": "3", "badge": "74D", "marketing": "LR AWD", "color": "DeepBlue", "wheels": "Pinwheel18",
     "kwh": 75.0, "efficiency": 0.1495, "dc_kw": 175, "lfp": False, "odometer": 18250.0, "commute": 0.86, "errand": 0.75, "trip": 0.45,
     "update_day": 11, "open_drive": {158, 520}, "no_address": {40, 131, 203, 410}, "missed_drive": {102, 290},
     "missed_charge": {250}, "open_charge": {190}, "empty_charge": {58, 211, 480}},
    {"name": "Demo Van", "model": "Y", "badge": "50", "marketing": "SR RWD", "color": "PearlWhite", "wheels": "Gemini19",
     "kwh": 59.0, "efficiency": 0.1450, "dc_kw": 140, "lfp": True, "odometer": 4120.0, "commute": 0.35, "errand": 0.6, "trip": 0.2,
     "update_day": 20, "open_drive": {150}, "no_address": {210}, "missed_drive": {77}, "missed_charge": {120},
     "open_charge": set(), "empty_charge": {33}},
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--days", type=int, default=800)
    parser.add_argument("--seed", type=int, default=20)
    parser.add_argument("--end", default=os.environ.get("DEMO_END"), help="last moment of the data in UTC, for example 2026-06-30T18:00; default is now")
    args = parser.parse_args()
    end = datetime.fromisoformat(args.end).replace(tzinfo=UTC) if args.end else datetime.now(UTC).replace(second=0, microsecond=0)
    start = (end - timedelta(days=args.days)).astimezone(TZ).replace(hour=1, minute=0, second=0).astimezone(UTC)
    args.out.mkdir(parents=True, exist_ok=True)
    db = Tables(args.out)
    stamp = {"inserted_at": start.strftime("%Y-%m-%d %H:%M:%S"), "updated_at": start.strftime("%Y-%m-%d %H:%M:%S")}
    for key, (name, lat, lon, _, road, number, postcode, city, country) in PLACES.items():
        db.add("addresses", display_name=f"{name}, {number}, {road}, {postcode} {city}, {country}", latitude=lat, longitude=lon,
               name=name, house_number=number, road=road, city=city, postcode=postcode, country=country, **stamp)
        if key in GEOFENCES:
            label = {"home": "Home", "work": "Work"}.get(key, name)
            db.add("geofences", id=GEOFENCES[key], name=label, latitude=lat, longitude=lon, radius=80,
                   cost_per_unit=0.31 if key == "home" else "", **stamp)
    weather = make_weather(random.Random(args.seed), start, end)
    for i, spec in enumerate(SPECS, 1):
        db.add("car_settings", id=i, lfp_battery=spec["lfp"], usable_kwh_new=spec["kwh"])
        db.add("cars", id=i, eid=i, vid=i, model=spec["model"], efficiency=spec["efficiency"], vin=f"DEMO-{i:04d}", name=spec["name"],
               trim_badging=spec["badge"], settings_id=i, exterior_color=spec["color"], wheel_type=spec["wheels"],
               display_priority=i, marketing_name=spec["marketing"], **stamp)
        rng = random.Random(args.seed * 100 + i)
        live(Car(db, rng, weather, i, spec, start, end), rng, start, end)
    db.close()
    print(", ".join(f"{t} {n}" for t, n in db.ids.items()))


if __name__ == "__main__":
    main()
