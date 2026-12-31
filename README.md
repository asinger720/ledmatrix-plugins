# LEDMatrix plugins

Animated plugins for [ChuckBuilds LEDMatrix](https://github.com/ChuckBuilds/LEDMatrix).
The animations need no network access or API keys (Game Day uses ESPN's free
data and, optionally, Yahoo Fantasy; Weather Window uses Open-Meteo's free data). All work on any panel size (art is drawn for 32px-tall panels and doubled on 64px-tall ones).

| Plugin | What it shows | Preview |
|---|---|---|
| [Astronaut Float](plugins/astronaut-float) | An astronaut drifting through parallax stars, with planets and shooting stars | ![](previews/astronaut-float.gif) |
| [Hoops Kid](plugins/hoops-kid) | A full-court pickup game with passes, threes, rebounds and a live score | ![](previews/hoops-kid.gif) |
| [Tennis Match](plugins/tennis-match) | Serves, rallies, aces and winners with random points and real tennis scoring (deuce, games, sets) | ![](previews/tennis-match.gif) |
| [Sunny Beach](plugins/sunny-beach) | Waves washing up the sand on a sunny day, with clouds, gulls, a palm tree and an umbrella | ![](previews/sunny-beach.gif) |
| [Under the Sea](plugins/under-the-sea) | An aquarium with fish, a pulsing jellyfish, a sea turtle, a crab, swaying seaweed and a bubbling treasure chest | ![](previews/under-the-sea.gif) |
| [Snow Day](plugins/snow-day) | A snowy village with a kid sledding, a snowman and smoking chimneys; day or night by the clock, with holiday lights and a sleigh in December | ![](previews/snow-day.gif) |
| [Santa's Sleigh](plugins/santa-sleigh) | Santa and his reindeer over a snowy town at night, dropping presents onto the roofs, with a countdown to Christmas | ![](previews/santa-sleigh.gif) |
| [Mount Olympus](plugins/mount-olympus) | A storm over Mount Olympus: a glowing temple above the clouds, lightning that lights the sky, rain and an eagle | ![](previews/mount-olympus.gif) |
| [Pegasus](plugins/pegasus-flight) | The winged horse flying over the sea at sunset, wings beating, with a gold sparkle trail | ![](previews/pegasus-flight.gif) |
| [Poseidon's Sea](plugins/poseidons-sea) | A Greek ship on a rolling night sea, a sea serpent that surfaces and Poseidon's trident rising from the waves | ![](previews/poseidons-sea.gif) |
| [Home Run](plugins/home-run) | A pitch, a home-run swing, and the ball followed to the wall as the outfielder leaps and misses | ![](previews/home-run.gif) |
| [Touchdown](plugins/touchdown) | A deep pass or a run that goes the distance, followed to the end zone, with missed tackles and a spike | ![](previews/touchdown.gif) |
| [Surf Kid](plugins/surf-kid) | A kid paddles into a wave and surfs it: carves, an air off the lip, a barrel, then a shaka or a wipeout | ![](previews/surf-kid.gif) |
| [Strike Cam](plugins/strike-cam) | Bowling from inside the ball: down the lane over the arrows, into the pocket in slow motion and through the pins, with splits, gutter balls and spares | ![](previews/strike-cam.gif) |
| [Race Day](plugins/race-day) | A car race from behind your car: start lights, three laps of corners and overtakes, then the chequered flag, on sunny, sunset and night tracks | ![](previews/race-day.gif) |
| [Long Jump](plugins/long-jump) | Sprint, hit the board, hang in the air and splash into the sand, then the tape comes out; three tries, with fouls and new bests | ![](previews/long-jump.gif) |
| [Triple Jump](plugins/triple-jump) | A sprint, then HOP, STEP and JUMP into the sand, each called out as it happens; three tries, with fouls and new bests | ![](previews/triple-jump.gif) |
| [Discus](plugins/discus-throw) | Wind up, spin across the circle, then ride along with the disc over the distance lines until it lands; three throws, and the odd one in the net | ![](previews/discus-throw.gif) |
| [Relay Race](plugins/relay-race) | A 4x100 relay with a staggered start, baton hand-offs in the exchange zones, lead changes and a sprint for the tape | ![](previews/relay-race.gif) |
| [100 Meter Sprint](plugins/sprint-100) | A heat and then the final: out of the blocks, a running clock, lead changes and a slow-motion lunge for the tape | ![](previews/sprint-100.gif) |
| [Javelin](plugins/javelin-throw) | Run up, plant and throw, then ride along with the javelin until it sticks in the grass and quivers; three throws, and the odd flat one | ![](previews/javelin-throw.gif) |
| [Game Day](plugins/game-day) | Your teams' live NBA/MLB/NFL games: big score (ChuckBuilds' look), then shrunk with scrolling stats; plus your Yahoo fantasy basketball matchup | ![](previews/game-day.gif) |
| [Weather Window](plugins/weather-window) | The weather outside as the background: sun, clouds, rain, snow, fog or lightning by real sunrise and sunset, with the temperature over it | ![](previews/weather-window.gif) |
| [Lava Name](plugins/lava-name) | Any name in big rounded letters with lava lamp wax rising and sinking inside them; pick the name, colors and look | ![](previews/lava-name.gif) |
| [Sports Hour](plugins/sports-hour) | Runs the sports schedule: only games while one is live, sports scores and headlines for a few minutes each hour, fun plugins the rest of the day. Draws nothing itself | |

## Install

Copy a plugin folder into the Pi's LEDMatrix plugin directory and restart:

```bash
scp -r plugins/sunny-beach ledpi@ledpi:~/LEDMatrix/plugin-repos/
ssh ledpi@ledpi "sudo systemctl restart ledmatrix"
```

Then enable it in the web UI and drag it into the rotation. Each plugin's own
README lists its settings.

`plugins.json` is a plugin registry in the same format as ChuckBuilds' own
repo, so this repo can also be added as a plugin source in the web UI's
Plugin Manager. That only works if the repo is public, because the Pi
downloads it without signing in to GitHub.

## Layout

```
plugins/<plugin-id>/   one folder per plugin (manifest.json, manager.py, scene renderer)
plugins.json           registry listing every plugin and its folder
previews/              128x32 preview GIFs
```
