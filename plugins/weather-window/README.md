# Weather Window

The weather outside, as the background. The whole panel becomes a small scene
of what it is doing right now, with the temperature written over it.

- **Sky:** follows your real sunrise and sunset, from night to orange dusk to blue
- **Sun and moon:** cross the sky through the day and night; the moon shows its real phase
- **Clouds:** more or fewer with the real cloud cover, drifting with the wind
- **Rain, snow, icy rain, hail, fog and thunderstorms:** light to heavy, blown by the real wind
- **Rain ahead:** when it is dry now, says when rain or snow is likely, such as RAIN 3PM 60%
- **Snow on the ground:** the hills and the roof turn white when there is some

Works on any panel size. Art is drawn for 32px-tall panels and doubled for
64px-tall ones so pixels stay sharp.

Weather comes from [Open-Meteo](https://open-meteo.com), which is free and
needs no API key. It is checked every 15 minutes. If it can't be reached for
three hours, the panel says NO WEATHER instead of showing old numbers.

## Install

```bash
scp -r weather-window ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable **Weather Window** in the web UI and drag it into the rotation. It
uses the location already set in the stock Weather plugin, so there is nothing
else to fill in.

## Settings

| Setting | Default | What it does |
|---|---|---|
| display_duration | 30 | Seconds to show the weather in the rotation |
| location_city | blank | Leave blank to use the location already set in the Weather plugin (or LEDMatrix's own) |
| location_state | blank | State or province; picks the right town when several share a name |
| location_country | blank | Two-letter country code, such as US |
| location_latitude | blank | Exact latitude; with both set, the city is not looked up |
| location_longitude | blank | Exact longitude; with both set, the city is not looked up |
| units | imperial | imperial = Fahrenheit and mph, metric = Celsius and km/h |
| show_condition | true | Show the conditions in words under the temperature |
| show_high_low | true | Show today's high and low |
| show_feels_like | true | Show the feels-like temperature (where it fits) |
| show_wind | true | Show the wind speed when it is 10 mph or more (wide panels) |
| show_rain_ahead | true | When it is dry now, show when rain or snow is likely in the next 12 hours, such as RAIN 3PM 60% |
| rain_ahead_chance | 40 | How likely it must be (percent) before it is shown |
| show_clock | false | Show the time |
| lightning | true | Show lightning bolts and a soft glow in thunderstorms |
| try_scene | off | Preview a background. The numbers stay real; set back to off for the real weather |
| try_time | auto | Preview a time of day. Auto follows the real sunrise and sunset |
| speed | 1.0 | Animation speed (1.0 = normal) |
| fps | 30 | Frames per second (lower it on a Pi Zero or older Pi) |
| weather_refresh | 900 | Seconds between weather checks |

## Files

- `manager.py`: LEDMatrix plugin class (location, weather data, text)
- `weather_scene.py`: the scene renderer (Pillow + numpy, no LEDMatrix imports)
