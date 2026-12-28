# Sports Hour

Runs the panel's sports schedule. It draws nothing itself:

- **A game is live:** Game Day takes over with live priority. If Game Day
  isn't installed or isn't showing that game, the scoreboard that has it is
  let through. Plugins set to *Hide while a game is live* stay off; others
  keep rotating, so tick that box on the ones you want hidden.
- **No game, top of the hour:** for the first `update_minutes` (5 by
  default) of every hour between `day_start` and `day_end`, the sports
  plugins (scoreboards, News Ticker, leaderboard) rotate. With
  `sports_only_during_update` on, every other plugin that has a schedule
  hides for those minutes, if a sports plugin is running to show instead.
- **The rest of the day:** the sports plugins hide and the fun plugins,
  clock and weather rotate.

It works by rewriting LEDMatrix's per-plugin schedules (the Schedule tab)
when the state changes, about twice an hour. Hidden plugins stay loaded,
so their data stays fresh and Game Day can still draw with the scoreboards'
code. Sports Hour schedules itself permanently off so it never takes a turn.

Notes:

- Needs LEDMatrix 3.9.0 or later, which added plugin schedules.
- While a plugin is hidden, the Schedule tab shows it as 00:00 to 00:00. Its
  own schedule is kept and put back afterwards. The clock and Game Day are
  never touched.
- Turning Sports Hour off or removing it puts every plugin back on its own
  schedule.
- Version 1.0.0 replaced custom plugin schedules with 07:00 to 21:00. Those
  can't be recovered automatically: set them again in the Schedule tab.
