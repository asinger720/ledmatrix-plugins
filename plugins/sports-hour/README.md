# Sports Hour

Runs the panel's sports schedule. It draws nothing itself:

- **A game is live:** only the games show. Game Day takes over with live
  priority, and every plugin set to *Hide while a game is live* stays off.
- **No game, top of the hour:** for the first `update_minutes` (5 by
  default) of every hour between `day_start` and `day_end`, the sports
  plugins (scoreboards, News Ticker, leaderboard) rotate. With
  `sports_only_during_update` on, everything else hides for those minutes.
- **The rest of the day:** the sports plugins hide and the fun plugins,
  clock and weather rotate.

It works by rewriting LEDMatrix's per-plugin schedules (the Schedule tab)
when the state changes, about twice an hour. Hidden plugins stay loaded,
so their data stays fresh and Game Day can still draw with the scoreboards'
code. Sports Hour schedules itself permanently off so it never takes a turn.

Notes:

- It manages the schedules of the sports plugins and of every plugin with a
  day window, so edit `day_start` / `day_end` here rather than those
  plugins' windows in the Schedule tab. The clock and Game Day are never
  touched.
- Turning Sports Hour off puts every managed plugin back on its day window.
- "A game is live" is the same test LEDMatrix uses for *Hide while a game is
  live*: any plugin reporting live content.
