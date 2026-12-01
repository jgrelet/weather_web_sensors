def _first(data, keys, default="-"):
    for key in keys:
        value = data.get(key)
        if value is not None:
            return value
    return default


def _find_metric_key(data, keys):
    for key in keys:
        if key in data:
            return key
    return None


def _to_float(value):
    try:
        return float(value)
    except Exception:
        return None


def _fmt_value(value, digits=2, default="-"):
    numeric = _to_float(value)
    if numeric is None:
        return default
    return ("{:." + str(digits) + "f}").format(numeric)


def _fmt_stat_block(data, keys, unit="", digits=2):
    key = _find_metric_key(data, keys)
    if key is None:
        return ""

    mean = data.get(key + "_mean")
    median = data.get(key + "_median")
    stddev = data.get(key + "_stddev")
    samples = data.get(key + "_samples")
    if mean is None and median is None and stddev is None and samples is None:
        return ""

    parts = []
    if mean is not None:
        parts.append("mean {}{}".format(_fmt_value(mean, digits), unit))
    if median is not None:
        parts.append("median {}{}".format(_fmt_value(median, digits), unit))
    if stddev is not None:
        parts.append("stddev {}{}".format(_fmt_value(stddev, digits), unit))
    if samples is not None:
        parts.append("n {}".format(samples))
    return "<p class=\"stats\">{}</p>".format(" | ".join(parts))


def _fmt_datetime(ts):
    if not ts or len(ts) < 6:
        return "-"
    return "{:04d}/{:02d}/{:02d} {:02d}:{:02d}:{:02d}".format(
        ts[0], ts[1], ts[2], ts[3], ts[4], ts[5]
    )


def render_html(data, refresh_seconds=8, ntp_message=None, current_dt=None, timezone_label="Local"):
    ntp_banner = ""
    if ntp_message:
        ntp_banner = '<div class="ntp-banner">{}</div>'.format(ntp_message)
    current_time = _fmt_datetime(current_dt)
    return """<html>
    <head>
      <title>XIAO ESP32C3 Weather</title>
      <meta http-equiv="refresh" content="{refresh}">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <style>
        html {{font-family: Arial; text-align: center;}}
        body {{margin: 0; background: #f4f5f7; color: #1c2330;}}
        .topnav {{background: #f8af73; padding: 12px;}}
        .cards {{max-width: 980px; margin: 1rem auto; display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));}}
        .card {{background: #fff; border-radius: 8px; padding: 0.8rem; box-shadow: 2px 2px 10px rgba(0,0,0,.15);}}
        .reading {{font-size: 1.6rem;}}
        .stats {{font-size: 0.8rem; color: #536071; line-height: 1.4;}}
        .compare-wrap {{max-width: 980px; margin: 1rem auto 2rem; background: #fff; border-radius: 8px; box-shadow: 2px 2px 10px rgba(0,0,0,.15); padding: 0.8rem;}}
        .compare-table {{width: 100%; border-collapse: collapse;}}
        .compare-table th, .compare-table td {{border: 1px solid #ddd; padding: 0.5rem;}}
        .compare-table th {{background: #f1f3f5;}}
        .actions {{max-width: 980px; margin: 1rem auto; text-align: center;}}
        .btn {{display: inline-block; background: #1c2330; color: #fff; text-decoration: none; padding: 0.5rem 0.9rem; border-radius: 6px;}}
        .ntp-banner {{max-width: 980px; margin: 0.5rem auto 0; background: #e9f7ef; color: #1b5e20; border: 1px solid #c8e6c9; border-radius: 8px; padding: 0.6rem;}}
        .meta {{max-width: 980px; margin: 1rem auto 0; color: #536071;}}
      </style>
    </head>
    <body>
      <div class="topnav"><h2>XIAO ESP32C3 Weather station</h2><p>Date and time ({timezone_label}): {current_time}</p></div>
      <div class="actions"><a class="btn" href="/sync-ntp">Sync NTP now</a></div>
      {ntp_banner}
      <div class="meta"><p>Aggregation window: {agg_window}s | Samples: {agg_samples}</p></div>
      <div class="cards">
        <div class="card"><h4>Temperature</h4><p class="reading">{temp} C</p>{temp_stats}</div>
        <div class="card"><h4>Humidity</h4><p class="reading">{hum} %</p>{hum_stats}</div>
        <div class="card"><h4>Pressure</h4><p class="reading">{pres} hPa</p>{pres_stats}</div>
        <div class="card"><h4>Gas</h4><p class="reading">{gas} kOhm</p>{gas_stats}</div>
        <div class="card"><h4>Wind Speed</h4><p class="reading">{wspd} km/h</p>{wspd_stats}</div>
        <div class="card"><h4>Wind Direction</h4><p class="reading">{wdir} ({wdeg} deg)</p>{wdeg_stats}</div>
        <div class="card"><h4>Rain (window)</h4><p class="reading">{rain} mm</p>{rain_stats}</div>
        <div class="card"><h4>Rain (total)</h4><p class="reading">{raint} mm</p></div>
      </div>
      <div class="compare-wrap">
        <h3>Power and energy</h3>
        <p>Status: {energy_status} | Session: {energy_session}</p>
        <p>{voltage} V | {current} mA | {power} W</p>
        <p>Session: {energy_total} Wh over {energy_duration} s</p>
        <p>Window: {energy_window} Wh | Mean: {power_mean} W | Complete: {energy_complete}</p>
      </div>
    </body>
    </html>""".format(
        refresh=refresh_seconds,
        temp=_first(data, ["temperature_c", "sensor_bme680_temperature_c"]),
        hum=_first(data, ["humidity_pct", "sensor_bme680_humidity_pct"]),
        pres=_first(data, ["pressure_hpa", "sensor_bme680_pressure_hpa"]),
        gas=_first(data, ["gas_kohms", "sensor_bme680_gas_kohms"]),
        wspd=data.get("wind_speed_kmh", "-"),
        wdir=data.get("wind_dir_cardinal", "-"),
        wdeg=data.get("wind_dir_deg", "-"),
        rain=data.get("rain_mm", "-"),
        raint=data.get("rain_mm_total", "-"),
        temp_stats=_fmt_stat_block(
            data,
            [
                "temperature_c",
                "sensor_bme680_temperature_c",
            ],
            " C",
        ),
        hum_stats=_fmt_stat_block(
            data,
            [
                "humidity_pct",
                "sensor_bme680_humidity_pct",
            ],
            " %",
        ),
        pres_stats=_fmt_stat_block(
            data,
            ["pressure_hpa", "sensor_bme680_pressure_hpa"],
            " hPa",
        ),
        gas_stats=_fmt_stat_block(data, ["gas_kohms", "sensor_bme680_gas_kohms"], " kOhm"),
        wspd_stats=_fmt_stat_block(data, ["wind_speed_kmh"], " km/h"),
        wdeg_stats=_fmt_stat_block(data, ["wind_dir_deg"], " deg"),
        rain_stats=_fmt_stat_block(data, ["rain_mm"], " mm", digits=3),
        agg_window=data.get("aggregation_window_seconds", "-"),
        agg_samples=data.get("aggregation_samples", "-"),
        energy_status=data.get("energy_status", "waiting"),
        energy_session=data.get("energy_session", "-"),
        voltage=_fmt_value(data.get("supply_voltage_v"), 3),
        current=_fmt_value(data.get("supply_current_ma"), 2),
        power=_fmt_value(data.get("power_w"), 4),
        energy_total=_fmt_value(data.get("energy_total_wh"), 5),
        energy_duration=_fmt_value(data.get("energy_duration_s"), 1),
        energy_window=_fmt_value(data.get("energy_window_wh"), 5),
        power_mean=_fmt_value(data.get("power_window_mean_w"), 4),
        energy_complete=data.get("energy_window_complete", False),
        ntp_banner=ntp_banner,
        current_time=current_time,
        timezone_label=timezone_label,
    )
