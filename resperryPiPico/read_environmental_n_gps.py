from machine import Pin, I2C
import time
import bme280_float
import json

# -------------------------
# 1. Initialize I2C
# -------------------------

i2c = I2C(
    1,
    scl=Pin(7),
    sda=Pin(6),
    freq=100000
)

GPS_ADDR = 0x42

# -------------------------
# 2. Initialize BME280
# -------------------------

bme = bme280_float.BME280(
    i2c=i2c,
    address=0x77
)

# -------------------------
# 3. GPS variables
# -------------------------

gps_buffer = ""

latitude = None
longitude = None
gps_date = None
gps_time = None
gps_fix = False

# -------------------------
# 4. Convert GPS coordinates
# -------------------------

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

# -------------------------
# 5. Convert GPS time to Unix
# -------------------------

UNIX_OFFSET = 946684800

def gps_to_unix(gps_date, gps_time):

    day = int(gps_date[0:2])
    month = int(gps_date[2:4])
    year = 2000 + int(gps_date[4:6])

    hour = int(gps_time[0:2])
    minute = int(gps_time[2:4])
    second = int(float(gps_time[4:]))

    unix_time = time.mktime((
        year, month, day,
        hour, minute, second,
        0, 0
    ))

    return unix_time + UNIX_OFFSET

# -------------------------
# 6. Read GPS using I2C
# -------------------------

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

        gps_buffer += data.decode("ascii", "ignore")

        count -= size

    while "\n" in gps_buffer:

        line, gps_buffer = gps_buffer.split("\n", 1)

        line = line.strip()

        if line.startswith(("$GNRMC", "$GPRMC")):

            fields = line.split(",")

            if len(fields) < 10:
                continue

            if fields[2] == "A":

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

# -------------------------
# 7. Main program
# -------------------------

print("Environmental monitoring started")

while True:

    try:

        read_gps()

        # Read BME280
        temperature, pressure, humidity = bme.values

        # Convert BME280 strings to numbers
        temperature = float(temperature.replace("C", ""))
        pressure = float(pressure.replace("hPa", ""))
        humidity = float(humidity.replace("%", ""))

        # Generate Unix timestamp
        if gps_fix and gps_date and gps_time:

            timestamp = gps_to_unix(
                gps_date,
                gps_time
            )

        else:

            timestamp = None

        # Create JSON data
        measurement = {

            "unix_timestamp": timestamp,

            "latitude": latitude if gps_fix else None,

            "longitude": longitude if gps_fix else None,

            "temperature_C": temperature,

            "humidity_percent": humidity,

            "pressure_hPa": pressure

        }

        print(json.dumps(measurement))

    except Exception as e:

        print("Error:", e)

    time.sleep(2)