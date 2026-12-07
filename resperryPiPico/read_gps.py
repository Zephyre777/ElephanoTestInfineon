from machine import Pin, I2C
import time

# Initialize I2C0
i2c = I2C(
    1,
    scl=Pin(7),
    sda=Pin(6),
    freq=100000
)

GPS_ADDR = 0x42

# NMEA buffer
gps_buffer = ""

# Convert NMEA coordinate to decimal degrees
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


# Read GPS data from I2C FIFO
def read_gps():

    global gps_buffer

    # Read number of available bytes
    count_data = i2c.readfrom_mem(
        GPS_ADDR, 0xFD, 2
    )

    count = (count_data[0] << 8) | count_data[1]

    if count == 0:
        return

    # Read available data in small chunks
    count = min(count, 512)

    while count > 0:

        size = min(count, 32)

        data = i2c.readfrom_mem(
            GPS_ADDR, 0xFF, size
        )

        gps_buffer += data.decode("ascii", "ignore")

        count -= size

    # Process complete NMEA sentences
    while "\n" in gps_buffer:

        line, gps_buffer = gps_buffer.split("\n", 1)

        line = line.strip()

        if line.startswith(("$GNRMC", "$GPRMC")):
            

            fields = line.split(",")

            if len(fields) < 10:
                continue

            # Check GPS fix status
            if fields[2] != "A":
                print("Waiting for GPS fix...")
                continue

            latitude = convert_coordinate(
                fields[3], fields[4]
            )

            longitude = convert_coordinate(
                fields[5], fields[6]
            )

            gps_time = fields[1]
            gps_date = fields[9]

            # Format UTC timestamp
            timestamp = (
                "20" + gps_date[4:6] + "-"
                + gps_date[2:4] + "-"
                + gps_date[0:2] + " "
                + gps_time[0:2] + ":"
                + gps_time[2:4] + ":"
                + gps_time[4:] + " UTC"
            )

            print("----------------------")
            print("GPS FIX: VALID")
            print("Timestamp:", timestamp)
            print("Latitude:", latitude)
            print("Longitude:", longitude)


# Main loop
print("GPS I2C started")

while True:

    try:
        read_gps()

    except OSError as e:
        print("I2C Error:", e)

    time.sleep(0.1)