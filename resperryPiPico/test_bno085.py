from machine import Pin, I2C
import time

from bno08x import (
    BNO08X,
    BNO_REPORT_ROTATION_VECTOR
)

# I2C1: GP6 SDA, GP7 SCL
i2c = I2C(
    1,
    scl=Pin(7),
    sda=Pin(6),
    freq=100000,
    timeout=200000
)

print("I2C devices:", [hex(x) for x in i2c.scan()])

# Initialize BNO085
bno = BNO08X(i2c)

# 关键修复：指定 Quaternion 使用普通 Rotation Vector
bno.set_quaternion_euler_vector(BNO_REPORT_ROTATION_VECTOR)

print("BNO085 initialized")

# Enable Rotation Vector
bno.enable_feature(BNO_REPORT_ROTATION_VECTOR)

print("Rotation Vector enabled")

time.sleep(1)

while True:
    try:
        quat = bno.quaternion
        roll, pitch, yaw = bno.euler

        print("Quaternion:", quat)
        print("Roll:", roll)
        print("Pitch:", pitch)
        print("Yaw:", yaw)
        print("----------------------")

    except Exception as e:
        print("BNO085 error:", e)

    time.sleep(0.5)