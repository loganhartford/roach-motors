# Yahboom 4-Channel Encoder Motor Driver Module

Sources: uploaded introduction/control docs, uploaded Amazon product page, and Yahboom’s online docs/product pages.  

## Practical conclusion

This board is usable as-is. It is not a blank STM32 development board that you need to write firmware for before using.

It comes with firmware loaded on the onboard STM32 co-processor. The external controller, such as a Raspberry Pi, Jetson, STM32, Arduino, ESP32, or PC, only needs to send UART serial commands or I2C register writes. Yahboom’s docs also include a separate “How to Update the Firmware” section, which implies firmware update is optional maintenance, not required for normal use. ([Yahboom][1])

For fastest bring-up, use USB-C serial from a Raspberry Pi or laptop and send ASCII UART commands at `115200 8N1`. Yahboom’s USART tutorial says the mainboard can connect by USB to the driver board’s Type-C port, then the board typically appears as `/dev/ttyUSB0`; their example runs a Python script using `python3-serial`. ([Yahboom][2])

Use I2C if you want cleaner embedded integration from a Pi/microcontroller. The I2C slave address is `0x26`. Yahboom explicitly states that I2C and serial communication cannot be used at the same time; select one interface. ([Yahboom][3])

## Product overview

The 4-channel encoder motor driver module is a motor-control expansion board for small robots/smart cars. It integrates:

| Feature           | Details                                                                                                              |
| ----------------- | -------------------------------------------------------------------------------------------------------------------- |
| Motor channels    | 4 DC motor outputs                                                                                                   |
| Encoder support   | Hall encoder interfaces for closed-loop speed/encoder feedback                                                       |
| Co-processor      | Onboard STM32F103RCT6                                                                                                |
| Motor driver chip | AT8236, according to Amazon product image/page                                                                       |
| Host interfaces   | UART serial, I2C, USB-C UART                                                                                         |
| Supported hosts   | Raspberry Pi, Jetson Nano, STM32, MSPM0, Arduino-compatible boards, ESP32, PC                                        |
| Supported motors  | TT motors, Hall encoder TT motors, 520 motors, 310 DC gear motors                                                    |
| I2C address       | `0x26`                                                                                                               |
| UART config       | `115200`, no parity, no hardware flow control, 1 stop bit                                                            |
| Main use          | Send motor commands and read encoder/battery data without implementing low-level motor PWM/encoder logic on the host |

Yahboom’s product page describes it as a board with an STM32F103RCT6 co-processor that drives motors and obtains encoder data, communicating with the external master over I2C or serial. ([Yahboom][4])

## Electrical / mechanical specs

| Parameter                             | Value                                                   |
| ------------------------------------- | ------------------------------------------------------- |
| Recommended input voltage             | `5–12 V`                                                |
| 5 V pin current                       | `0.7 A`                                                 |
| 3.3 V pin current                     | `500 mA`                                                |
| Single motor continuous drive current | Default `4 A`, max output `5.5 A`                       |
| Dimensions                            | `56 × 65 × 13.4 mm`                                     |
| Encoder motor interface               | `PH2.0-6PIN`, Dupont socket                             |
| DC motor interface                    | `XH2.54-2PIN`                                           |
| Included items on Amazon listing      | 4-channel motor drive module, Type-C cable, power cable |

Power note from Yahboom/Amazon: use a supply matched to the motor. Yahboom says 520 motors should use about `12.6 V`; 310 motors or TT motors should use about `7.4 V`. Using the wrong supply can cause power issues or damage. ([Yahboom][4])

## Motor channel mapping

| Board channel | Robot car position                    |
| ------------- | ------------------------------------- |
| `M1`          | Upper-left motor / left front wheel   |
| `M2`          | Lower-left motor / left rear wheel    |
| `M3`          | Upper-right motor / right front wheel |
| `M4`          | Lower-right motor / right rear wheel  |

## Communication modes

### UART / USB-C serial

Use this for bring-up.

| Setting                              | Value                                                          |
| ------------------------------------ | -------------------------------------------------------------- |
| Baud rate                            | `115200`                                                       |
| Data bits                            | `8`                                                            |
| Parity                               | None                                                           |
| Stop bits                            | `1`                                                            |
| Flow control                         | None                                                           |
| Command format                       | ASCII strings ending in `#`                                    |
| Success response for config commands | Usually `command + OK`                                         |
| Runtime motor commands               | Usually no response unless encoder upload/reporting is enabled |

Example from Pi or Linux host:

```bash
python3 -m pip install pyserial
```

```python
import serial
import time

ser = serial.Serial("/dev/ttyUSB0", 115200, timeout=1)

def send(cmd):
    ser.write(cmd.encode())
    time.sleep(0.1)
    print(ser.read_all().decode(errors="ignore"))

send("$read_vol#")
send("$mtype:3#")
send("$pwm:300,300,300,300#")
time.sleep(2)
send("$pwm:0,0,0,0#")
```

If connected via USB-C, check enumeration:

```bash
ls -l /dev/ttyUSB*
```

or:

```bash
dmesg | grep -i tty
```

### I2C

Use this if wiring to a Pi, STM32, ESP32, or other controller and you want register-level control.

| Parameter         | Value                                          |
| ----------------- | ---------------------------------------------- |
| I2C slave address | `0x26`                                         |
| Required lines    | `SDA`, `SCL`, `GND`, power                     |
| Constraint        | Do not use I2C and UART control simultaneously |

For Raspberry Pi, basic detection:

```bash
sudo raspi-config
sudo apt install i2c-tools
i2cdetect -y 1
```

Expected device:

```text
0x26
```

## UART command reference

### Configuration commands

| Command           | Purpose                                       | Example               | Saved after power-off | Notes                                                                                     |
| ----------------- | --------------------------------------------- | --------------------- | --------------------- | ----------------------------------------------------------------------------------------- |
| `$mtype:x#`       | Configure motor type                          | `$mtype:1#`           | Yes                   | `1`: 520 motor, `2`: 310 motor, `3`: TT motor with encoder, `4`: TT motor without encoder |
| `$deadzone:xxxx#` | Configure PWM deadband                        | `$deadzone:1650#`     | Yes                   | Range `0–3600`; default about `1600`                                                      |
| `$mline:xx#`      | Configure encoder magnetic ring / phase lines | `$mline:13#`          | Yes                   | Important for encoder motors                                                              |
| `$mphase:xx#`     | Configure motor reduction ratio               | `$mphase:40#`         | Yes                   | Important for encoder motors                                                              |
| `$wdiameter:xx#`  | Configure wheel diameter in mm                | `$wdiameter:50#`      | Yes                   | Affects calculated speed, not raw encoder counts                                          |
| `$MPID:p,i,d#`    | Configure PID values                          | `$MPID:1.5,0.03,0.1#` | Yes                   | Valid for encoder motors; changing PID restarts the chip                                  |
| `$flash_reset#`   | Restore factory defaults                      | `$flash_reset#`       | N/A                   | Module restarts after this command                                                        |

### Runtime commands

| Command             | Purpose                       | Example                | Notes                                                                                                            |
| ------------------- | ----------------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `$spd:m1,m2,m3,m4#` | Closed-loop speed control     | `$spd:100,-100,0,50#`  | Encoder motors only. Range `-1000–1000`. PID remains active even at speed `0`, so wheels resist manual rotation. |
| `$pwm:m1,m2,m3,m4#` | Direct PWM control            | `$pwm:0,-520,300,800#` | Works without encoders. Range `-3600–3600`. Use `$pwm:0,0,0,0#` to fully stop/free PWM drive.                    |
| `$upload:a,b,c#`    | Enable encoder data reporting | `$upload:1,0,0#`       | `a`: total encoder counts, `b`: real-time 10 ms encoder data, `c`: wheel speed                                   |
| `$read_flash#`      | Query flash variables         | `$read_flash#`         | Returns stored config                                                                                            |
| `$read_vol#`        | Read battery voltage          | `$read_vol#`           | Example response: `$Battery:7.40V#`                                                                              |

### Encoder upload responses

| Enabled field | Meaning                             | Response format      |
| ------------- | ----------------------------------- | -------------------- |
| First field   | Total encoder data                  | `$MAll:M1,M2,M3,M4#` |
| Second field  | Real-time encoder pulse data, 10 ms | `$MTEP:M1,M2,M3,M4#` |
| Third field   | Wheel speed                         | `$MSPD:M1,M2,M3,M4#` |

Example:

```text
$upload:1,1,1#
```

enables all three encoder/speed report types.

## I2C register map

I2C device address: `0x26`.

| Register | R/W | Type          | Range / Length | Purpose                                         | Encoding                                                          |
| -------- | --: | ------------- | -------------- | ----------------------------------------------- | ----------------------------------------------------------------- |
| `0x01`   |   W | `uint8_t`     | `1–4`          | Motor type                                      | `1`: 520, `2`: 310, `3`: TT with encoder, `4`: TT without encoder |
| `0x02`   |   W | `uint16_t`    | `0–3600`       | Motor deadband                                  | Dead zone value                                                   |
| `0x03`   |   W | `uint16_t`    | `0–65535`      | Motor magnetic ring lines / encoder phase lines | From motor datasheet                                              |
| `0x04`   |   W | `uint16_t`    | `0–65535`      | Motor reduction ratio                           | From motor datasheet                                              |
| `0x05`   |   W | `float`       | 4 bytes        | Wheel diameter in mm                            | Float bytes, little-endian first                                  |
| `0x06`   |   W | `int16_t × 4` | `-1000–1000`   | Closed-loop speed control                       | Big-endian, 2 bytes per motor                                     |
| `0x07`   |   W | `int16_t × 4` | `-3600–3600`   | Direct PWM control                              | Big-endian, 2 bytes per motor                                     |
| `0x08`   |   R | `uint16_t`    | 2 bytes        | Battery voltage                                 | `(buf[0] << 8 \| buf[1]) / 10.0`                                  |
| `0x10`   |   R | `int16_t`     | 2 bytes        | M1 real-time encoder pulse data, 10 ms          | `buf[0] << 8 \| buf[1]`                                           |
| `0x11`   |   R | `int16_t`     | 2 bytes        | M2 real-time encoder pulse data, 10 ms          | `buf[0] << 8 \| buf[1]`                                           |
| `0x12`   |   R | `int16_t`     | 2 bytes        | M3 real-time encoder pulse data, 10 ms          | `buf[0] << 8 \| buf[1]`                                           |
| `0x13`   |   R | `int16_t`     | 2 bytes        | M4 real-time encoder pulse data, 10 ms          | `buf[0] << 8 \| buf[1]`                                           |
| `0x20`   |   R | `int16_t`     | 2 bytes        | M1 total encoder high word                      | Combine with `0x21`                                               |
| `0x21`   |   R | `int16_t`     | 2 bytes        | M1 total encoder low word                       | `data = high[0]<<24 \| high[1]<<16 \| low[0]<<8 \| low[1]`        |
| `0x22`   |   R | `int16_t`     | 2 bytes        | M2 total encoder high word                      | Combine with `0x23`                                               |
| `0x23`   |   R | `int16_t`     | 2 bytes        | M2 total encoder low word                       | Same as M1                                                        |
| `0x24`   |   R | `int16_t`     | 2 bytes        | M3 total encoder high word                      | Combine with `0x25`                                               |
| `0x25`   |   R | `int16_t`     | 2 bytes        | M3 total encoder low word                       | Same as M1                                                        |
| `0x26`   |   R | `int16_t`     | 2 bytes        | M4 total encoder high word                      | Combine with `0x27`                                               |
| `0x27`   |   R | `int16_t`     | 2 bytes        | M4 total encoder low word                       | Same as M1                                                        |

Example speed write for register `0x06`:

| Motor |  Speed | Bytes       |
| ----- | -----: | ----------- |
| M1    |  `200` | `0x00 0xC8` |
| M2    | `-200` | `0xFF 0x38` |
| M3    |    `0` | `0x00 0x00` |
| M4    |  `500` | `0x01 0xF4` |

Full payload:

```text
00 C8 FF 38 00 00 01 F4
```

## Bring-up path

1. Power the board from a motor-appropriate supply:

   * TT / 310 motors: about `7.4 V`
   * 520 motors: about `12 V / 12.6 V`

2. Connect one motor first. Do not start with all four.

3. Connect the board to a laptop or Pi over USB-C.

4. Find the serial device:

```bash
ls -l /dev/ttyUSB*
```

5. Read battery voltage:

```text
$read_vol#
```

Expected response style:

```text
$Battery:7.40V#
```

6. Set the motor type:

For TT motor with encoder:

```text
$mtype:3#
```

For TT motor without encoder:

```text
$mtype:4#
```

7. For first motion test, use PWM, not closed-loop speed:

```text
$pwm:300,0,0,0#
```

Then stop:

```text
$pwm:0,0,0,0#
```

8. If using encoder motors, configure motor parameters:

```text
$mline:13#
$mphase:40#
$wdiameter:50#
```

Use actual motor datasheet values. The docs say encoder line count and reduction ratio are important for closed-loop speed control.

9. Test encoder reporting:

```text
$upload:1,1,1#
```

10. Test closed-loop speed:

```text
$spd:100,0,0,0#
```

Stop/free with:

```text
$pwm:0,0,0,0#
```

## Minimal Raspberry Pi UART test script

```python
import serial
import time

PORT = "/dev/ttyUSB0"

ser = serial.Serial(PORT, 115200, timeout=0.2)

def tx(cmd, delay=0.2):
    ser.reset_input_buffer()
    ser.write(cmd.encode())
    time.sleep(delay)
    return ser.read_all().decode(errors="replace")

print(tx("$read_vol#"))
print(tx("$mtype:3#"))
print(tx("$pwm:300,0,0,0#"))
time.sleep(1)
print(tx("$pwm:0,0,0,0#"))
print(tx("$upload:1,1,1#"))

t0 = time.time()
while time.time() - t0 < 3:
    line = ser.read_until(b"#")
    if line:
        print(line.decode(errors="replace"))
```

## Minimal Raspberry Pi I2C examples

Detect board:

```bash
i2cdetect -y 1
```

Python write PWM values to register `0x07`:

```python
from smbus2 import SMBus
import struct
import time

ADDR = 0x26
BUS = 1

def write_i16x4(reg, values):
    payload = bytearray()
    for v in values:
        payload += struct.pack(">h", v)
    with SMBus(BUS) as bus:
        bus.write_i2c_block_data(ADDR, reg, list(payload))

write_i16x4(0x07, [300, 0, 0, 0])
time.sleep(1)
write_i16x4(0x07, [0, 0, 0, 0])
```

Read battery voltage:

```python
from smbus2 import SMBus

ADDR = 0x26
BUS = 1

with SMBus(BUS) as bus:
    data = bus.read_i2c_block_data(ADDR, 0x08, 2)

voltage = ((data[0] << 8) | data[1]) / 10.0
print(voltage)
```

## What you likely need to do

For basic operation, you do not need to flash firmware or write motor-control firmware. You need to:

| Task                         |                 Required? | Why                                             |
| ---------------------------- | ------------------------: | ----------------------------------------------- |
| Flash STM32 firmware         |                        No | Board ships as a functional motor driver module |
| Send UART commands           |      Yes, if using serial | Simplest control path                           |
| Use I2C registers            |                  Optional | Better for embedded integration                 |
| Configure motor type         |               Usually yes | Must match encoder/no-encoder and motor class   |
| Configure encoder line count | Yes for closed-loop speed | Needed for correct speed control                |
| Configure reduction ratio    | Yes for closed-loop speed | Needed for correct speed calculation            |
| Configure wheel diameter     |                  Optional | Only affects speed/distance units               |
| Tune PID                     |                Usually no | Defaults are likely usable for first test       |
| Use direct PWM               |    Yes for first bring-up | Avoids encoder parameter dependency             |
| Use `$spd` closed-loop mode  |   Only for encoder motors | Requires correct encoder configuration          |

## Failure modes / gotchas

| Symptom                            | Likely cause                                                              | Fix                                                                  |
| ---------------------------------- | ------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| No UART response                   | Wrong serial device, cable is charge-only, wrong baud, no board power     | Use data-capable USB-C cable, check `/dev/ttyUSB*`, use `115200 8N1` |
| I2C device not visible             | I2C disabled, wrong bus, missing common ground, using UART simultaneously | Enable I2C, check wiring, use only one comms mode                    |
| Motor does not move with `$spd`    | Motor has no encoder or encoder config wrong                              | Use `$pwm` first; configure `$mtype`, `$mline`, `$mphase`            |
| Motor resists turning at speed `0` | PID still active in `$spd:0,0,0,0#`                                       | Use `$pwm:0,0,0,0#` to stop/free output                              |
| Speed reading wrong                | Wheel diameter, encoder lines, or reduction ratio wrong                   | Set motor-specific values                                            |
| Motor direction inverted           | Motor polarity/encoder A/B relationship differs                           | Swap motor leads or choose correct motor type/config                 |
| Board resets after config          | Some config commands cause STM32 restart                                  | Normal per docs                                                      |
| Board overheats / browns out       | Supply voltage/current mismatch or overloaded motors                      | Use correct battery voltage and current capacity                     |

## Recommendation

Use UART over USB-C first. Send:

```text
$read_vol#
$mtype:3#
$pwm:300,0,0,0#
$pwm:0,0,0,0#
```

If that works, the board is alive and already running firmware. After that, decide whether your final integration should be:

| Use case                    | Best interface                                  |
| --------------------------- | ----------------------------------------------- |
| Quick Pi-controlled robot   | USB-C UART                                      |
| Microcontroller integration | UART pins or I2C                                |
| Clean register-level API    | I2C                                             |
| Debugging from laptop       | USB-C UART                                      |
| Closed-loop speed control   | UART `$spd` or I2C `0x06`, after encoder config |
| Open-loop DC motor control  | UART `$pwm` or I2C `0x07`                       |

[1]: https://www.yahboom.net/study/Quad-MD-Module?utm_source=chatgpt.com "4-Channel Motor Drive Module repository"
[2]: https://www.yahboom.net/public/upload/upload-html/1740817239/4%20channel%20encoder%20motor%20driver%20module-USART.html?utm_source=chatgpt.com "4 channel encoder motor driver module-USART"
[3]: https://www.yahboom.net/public/upload/upload-html/1740656355/Drive%20motor%20and%20read%20encoder-IIC.html?utm_source=chatgpt.com "Drive motor and read encoder-IIC"
[4]: https://category.yahboom.net/products/quad-md-module?srsltid=AfmBOop_I-OUhA7MWE4f1GOw4zsSIImRZOowbN9QDFFikzHI14hsaAps&utm_source=chatgpt.com "4-Channel Encoder Motor Drive Module"
