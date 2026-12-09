from machine import Pin, I2C
import machine
import time
import bme280_float
import json
import os

from bno08x import (
    BNO08X,
    BNO_REPORT_ROTATION_VECTOR
)


# =====================================================
# 1. Settings
# =====================================================

CSV_FILE = "sensor_data.csv"

# Sampling interval: 10 seconds
SAMPLE_INTERVAL = 40000

# GPS reading interval: approximately 100 ms
GPS_INTERVAL = 1000

# Light sleep interval: 100 ms
SLEEP_INTERVAL = 1000

# Debug switch
DEBUG = True


CSV_HEADERS = [
    "unix_timestamp",
    "latitude",
    "longitude",
    "temperature_C",
    "humidity_percent",
    "pressure_hPa",
    "quaternion_x",
    "quaternion_y",
    "quaternion_z",
    "quaternion_w",
    "roll_deg",
    "pitch_deg",
    "yaw_deg"
]


# =====================================================
# 2. Initialize CSV
# =====================================================

try:
    file_exists = CSV_FILE in os.listdir()
except:
    file_exists = False

if not file_exists:

    with open(CSV_FILE, "w") as f:
        f.write(",".join(CSV_HEADERS) + "\n")

    print("New CSV file created:", CSV_FILE)

else:

    print("Existing CSV file found. Appending data.")


# =====================================================
# 3. Low power waiting function
# =====================================================

def low_power_wait(milliseconds):

    try:
        machine.lightsleep(milliseconds)

    except Exception:
        # Fallback if Light Sleep is unavailable
        time.sleep_ms(milliseconds)


# =====================================================
# 4. Initialize I2C
# =====================================================

i2c = I2C(
    1,
    scl=Pin(7),
    sda=Pin(6),
    freq=100000
)

GPS_ADDR = 0x42

print("I2C devices:", [hex(x) for x in i2c.scan()])


# =====================================================
# 5. Initialize BME280
# =====================================================

bme = bme280_float.BME280(
    i2c=i2c,
    address=0x77
)

print("BME280 initialized")


# =====================================================
# 6. Initialize BNO085
# =====================================================

bno = BNO08X(i2c)

bno.set_quaternion_euler_vector(
    BNO_REPORT_ROTATION_VECTOR
)

bno.enable_feature(
    BNO_REPORT_ROTATION_VECTOR
)

print("BNO085 initialized")

time.sleep(1)


# =====================================================
# 7. GPS variables
# =====================================================

gps_buffer = ""

latitude = None
longitude = None

gps_date = None
gps_time = None

gps_fix = False


# =====================================================
# 8. Convert GPS coordinates
# =====================================================

def convert_coordinate(value, direction):

    if not value:
        return None

    if direction in ("N", "S"):

        degrees = int(value[:2])
        minutes = float(value[2:])

    else:

        degrees = int(value[:3])
        minutes = float(value[3:])

    result = degrees + minutes / 60

    if direction in ("S", "W"):
        result = -result

    return result


# =====================================================
# 9. Convert GPS time to Unix
# =====================================================

def gps_to_unix(gps_date, gps_time):

    day = int(gps_date[0:2])
    month = int(gps_date[2:4])
    year = 2000 + int(gps_date[4:6])

    hour = int(gps_time[0:2])
    minute = int(gps_time[2:4])
    second = int(float(gps_time[4:]))

    days = 0

    for y in range(1970, year):

        days += 366 if (
            y % 4 == 0 and
            (y % 100 != 0 or y % 400 == 0)
        ) else 365

    month_days = [
        31, 28, 31, 30, 31, 30,
        31, 31, 30, 31, 30, 31
    ]

    leap_year = (
        year % 4 == 0 and
        (year % 100 != 0 or year % 400 == 0)
    )

    if leap_year:
        month_days[1] = 29

    for m in range(1, month):
        days += month_days[m - 1]

    days += day - 1

    timestamp = (
        days * 86400 +
        hour * 3600 +
        minute * 60 +
        second
    )

    return timestamp


# =====================================================
# 10. Read GPS
# =====================================================

def read_gps():

    global gps_buffer
    global latitude, longitude
    global gps_date, gps_time, gps_fix

    count_data = i2c.readfrom_mem(
        GPS_ADDR, 0xFD, 2
    )

    count = (count_data[0] << 8) | count_data[1]

    if count == 0:
        return

    count = min(count, 512)

    while count > 0:

        size = min(count, 32)

        data = i2c.readfrom_mem(
            GPS_ADDR, 0xFF, size
        )

        gps_buffer += data.decode(
            "ascii", "ignore"
        )

        count -= size

    while "\n" in gps_buffer:

        line, gps_buffer = gps_buffer.split("\n", 1)

        line = line.strip()

        if line.startswith(("$GNRMC", "$GPRMC")):

            fields = line.split(",")

            if len(fields) < 10:
                continue

            if fields[2] == "A" and fields[1] and fields[9]:

                latitude = convert_coordinate(
                    fields[3], fields[4]
                )

                longitude = convert_coordinate(
                    fields[5], fields[6]
                )

                gps_time = fields[1]
                gps_date = fields[9]

                gps_fix = True

            elif fields[2] == "V":

                gps_fix = False


# =====================================================
# 11. Read BNO085
# =====================================================

def read_imu():

    try:

        quaternion = bno.quaternion

        roll, pitch, yaw = bno.euler

        return (
            quaternion[0],
            quaternion[1],
            quaternion[2],
            quaternion[3],
            roll,
            pitch,
            yaw
        )

    except Exception as e:

        print("BNO085 reading error:", e)

        return (
            None, None, None, None,
            None, None, None
        )


# =====================================================
# 12. Save data to CSV
# =====================================================

def save_to_csv(measurement):

    with open(CSV_FILE, "a") as f:

        row = []

        for value in measurement:

            if value is None:
                row.append("")
            else:
                row.append(str(value))

        f.write(",".join(row) + "\n")

    if DEBUG:
        print("CSV data saved")


# =====================================================
# 13. Main program
# =====================================================

print("Starting sensor monitoring...")
print("Saving data to:", CSV_FILE)
print("Sampling interval: 10 seconds")
print("GPS reading interval: 100 ms")
print("Light Sleep enabled")

last_output_time = time.ticks_ms()
last_gps_read_time = time.ticks_ms()
last_wait_message = time.ticks_ms()

first_sample = True


while True:

    try:

        current_time = time.ticks_ms()

        # =============================================
        # Read GPS approximately every 100 ms
        # =============================================

        if time.ticks_diff(
            current_time, last_gps_read_time
        ) >= GPS_INTERVAL:

            read_gps()

            last_gps_read_time = time.ticks_ms()

        # =============================================
        # Wait for GPS fix
        # =============================================

        if not gps_fix:

            current_time = time.ticks_ms()

            if time.ticks_diff(
                current_time, last_wait_message
            ) >= 5000:

                if DEBUG:
                    print("Waiting for GPS data...")

                last_wait_message = current_time

            low_power_wait(SLEEP_INTERVAL)
            continue

        # =============================================
        # First sample immediately after GPS fix
        # =============================================

        if first_sample:

            last_output_time = (
                time.ticks_ms() - SAMPLE_INTERVAL
            )

            first_sample = False

        # =============================================
        # Check 10-second sampling interval
        # =============================================

        current_time = time.ticks_ms()

        if time.ticks_diff(
            current_time, last_output_time
        ) < SAMPLE_INTERVAL:

            low_power_wait(SLEEP_INTERVAL)
            continue

        last_output_time = current_time

        # =============================================
        # Read BME280
        # =============================================

        temperature, pressure, humidity = bme.values

        temperature = float(
            temperature.replace("C", "")
        )

        pressure = float(
            pressure.replace("hPa", "")
        )

        humidity = float(
            humidity.replace("%", "")
        )

        # =============================================
        # Read BNO085
        # =============================================

        imu_data = read_imu()

        # =============================================
        # GPS timestamp
        # =============================================

        timestamp = gps_to_unix(
            gps_date,
            gps_time
        )

        # =============================================
        # Create measurement
        # =============================================

        measurement = [

            timestamp,

            latitude,
            longitude,

            temperature,
            humidity,
            pressure,

            imu_data[0],
            imu_data[1],
            imu_data[2],
            imu_data[3],

            imu_data[4],
            imu_data[5],
            imu_data[6]
        ]

        # =============================================
        # Save CSV
        # =============================================

        save_to_csv(measurement)

        # =============================================
        # Print JSON
        # =============================================

        if DEBUG:

            json_data = dict(
                zip(CSV_HEADERS, measurement)
            )

            print(json.dumps(json_data))

    except Exception as e:

        print("Error:", e)

        low_power_wait(1000)
