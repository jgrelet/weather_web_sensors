from machine import ADC, Pin


class WindDirectionSensor:
    def __init__(self, adc_pin=3, attenuation_db=11, lookup=None):
        self._adc = ADC(Pin(adc_pin))
        attenuation = {0: ADC.ATTN_0DB, 2.5: ADC.ATTN_2_5DB,
                       6: ADC.ATTN_6DB, 11: ADC.ATTN_11DB}
        self._adc.atten(attenuation[attenuation_db])
        self._lookup = lookup or []

    def read(self):
        value = self._adc.read_u16()
        for threshold, degrees, cardinal in self._lookup:
            if value <= threshold:
                return {
                    "wind_dir_raw": value,
                    "wind_dir_deg": degrees,
                    "wind_dir_cardinal": cardinal,
                }
        return {
            "wind_dir_raw": value,
            "wind_dir_deg": None,
            "wind_dir_cardinal": "-",
        }
