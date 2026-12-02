# ----------------------------------------------------------------------------
# picow_zero_base_rev1_ii57.py: HAL for PicoW-Zero-Base-Rev1 board
#                               attached to an Inky-Impression 5.7"
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/circuitpython-base-app
# ----------------------------------------------------------------------------

from adafruit_bus_device.i2c_device import I2CDevice
import board
import busio
from digitalio import DigitalInOut, Pull, Direction
import displayio
import fourwire
import struct
import supervisor
import time

from .hal_base import HalBase

LOG_SRC = "PicoW-Zero-Base-Rev1-II57"
class HalPicoWZeroBaseII57(HalBase):
  """ PicoWZeroBaseII57 specific HAL-class """

  def __init__(self):
    """ constructor """
    super().__init__()
    self.eink = True
    self.gamut = "acep_7colour"
    self.RTC = "PCF8563"
    self.LED = board.LED_ACT

    # pin to request poweroff
    self._done           = DigitalInOut(board.GP4)
    self._done.direction = Direction.OUTPUT
    self._done.value     = 0

    # BUTTONS is empty in super-class, but might be tweaked in hw_config
    if not getattr(self,"BUTTONS",None):
      # format is ([pin, ...], value, pull)
      self.BUTTONS = ([board.SW_A, board.SW_B, board.SW_C, board.SW_D,],
                      False, True)
    if not getattr(self,"button_names",None):
      self.button_names = ["A", "B", "C", "D"]
    if not getattr(self,"WAKE_PINS",None):
      # format is ([pin, ...], value, edge, pull)
      self.WAKE_PINS = ([board.SW_A, board.SW_B, board.SW_C, board.SW_D,],
                        False, True, True)
    if not getattr(self,"w_button_names",None):
      self.w_button_names = ["A", "B", "C", "D",]

  # --- helper-function for Inky-displays   ------------------------------------

  def _get_inky_info(self):
    """ try to return tuple (width,height,color) """
    COLOR = [None, 'black', 'red', 'yellow', None, 'acep7', 'e673', 'el133']

    EE_ADDR = 0x50
    i2c_device = I2CDevice(board.I2C(),EE_ADDR)
    buffer = bytearray(29)
    with i2c_device as i2c:
      i2c.write(bytes([0x00])+bytes([0x00]))
      i2c.write_then_readinto(bytes([0x00]),buffer)

    data = struct.unpack('<HHBBB22s',buffer)
    if data[4] == 14:
      return [data[0],data[1],'acep7']
    elif data[4] == 21:
      return [data[0],data[1],'el133']
    elif data[4] == 22:
      return [data[0],data[1],'e673']
    else:
      return [data[0],data[1],COLOR[data[2]]]


  def get_display(self, hal):
    """ create display for Inky-Impression """

    SCK_PIN   = board.SCLK if hasattr(board, "SCLK") else board.SCK
    MOSI_PIN  = board.MOSI
    MISO_PIN  = board.MISO
    DC_PIN    = board.GPIO22
    RST_PIN   = board.GPIO27
    CS_PIN    = board.CE0
    BUSY_PIN  = board.GPIO17

    displayio.release_displays()
    spi = busio.SPI(SCK_PIN,MOSI=MOSI_PIN,MISO=MISO_PIN)
    display_bus = fourwire.FourWire(
      spi, command=DC_PIN, chip_select=CS_PIN, reset=RST_PIN, baudrate=1000000
    )

    width, height, inky_type = self._get_inky_info()
    if inky_type == 'acep7':
      import adafruit_spd1656
      display = adafruit_spd1656.SPD1656(display_bus,busy_pin=BUSY_PIN,
                                         width=width,height=height,
                                         refresh_time=28,
                                         seconds_per_frame=40)
    elif inky_type == 'e673':
      import spectra6
      display = spectra6.Inky_673(display_bus,busy_pin=BUSY_PIN)
    else:
      raise ValueError("unsupported display")
    display.auto_refresh = False
    display.root_group = None
    return display

  # --- power off system   ---------------------------------------------------

  def shutdown(self, wakeup):
    """ turn off power by pulling GP4 high.
    This is a noop if not connected to a control-board.
    """
    self.log(LOG_SRC, "shutdown() started")
    if wakeup and self._rtc_ext:
      self._rtc_ext.set_alarm(wakeup)
    self._done.value = 1
    time.sleep(0.2)
    self._done.value = 0
    time.sleep(0.5)

  # --- query wake-pin   -----------------------------------------------------

  def get_wake_button(self):
    """ return wake button index or None (e.g. for time-alarm) """

    if supervisor.runtime.usb_connected:
      # waking up from fake deep-sleep
      return super().get_wake_button()

    # else query button pressed during power on
    for index, pin in enumerate(self.WAKE_PINS[0]):
      if board.ON_RESET_PRESSED(pin):
        return index
    return None

impl = HalPicoWZeroBaseII57()
