## Part 3: missed-flag audit (last 60 days)

Window 2026-10-10 to 2026-12-09; 408 saved engine runs read for causes.

### nhl_bounce_home_ml: 33 replay triggers, 10 filled, 23 missed (before the rule existed 15, filter 8)

| Start (UTC) | Game | Cause | Detail | Result |
|---|---|---|---|---|
| 2026-10-10T23:00Z | UTA @ BUF | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | L |
| 2026-10-14T00:15Z | MIN @ WPG | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-16T00:00Z | STL @ MIN | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-21T01:40Z | DET @ SEA | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-24T23:00Z | NYR @ OTT | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-24T23:00Z | BUF @ WSH | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-26T23:00Z | LA @ NYR | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | L |
| 2026-10-29T01:00Z | NJ @ COL | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-29T02:00Z | TOR @ SEA | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-10-30T00:00Z | MTL @ DAL | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | L |
| 2026-10-31T17:00Z | CHI @ BOS | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-11-01T00:00Z | CBJ @ DAL | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-11-01T23:00Z | EDM @ NYR | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | L |
| 2026-11-04T00:00Z | DAL @ WSH | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | L |
| 2026-11-05T03:00Z | CGY @ SEA | before the rule existed | the engine first fired nhl_bounce_home_ml at 2026-11-05T19:20:52Z | W |
| 2026-11-20T00:00Z | BUF @ WSH | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | L |
| 2026-11-20T02:00Z | ANA @ COL | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | W |
| 2026-11-20T02:40Z | VAN @ SEA | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs nhl_skid_fade_road) | W |
| 2026-11-21T23:00Z | BUF @ FLA | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | W |
| 2026-11-21T23:00Z | PIT @ NSH | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | W |
| 2026-11-28T21:00Z | MTL @ VGK | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | W |
| 2026-12-03T01:00Z | PIT @ STL | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | L |
| 2026-12-08T00:00Z | CBJ @ TB | filter | flagged, then voided: Untracked: systems conflict (nhl_bounce_home_ml vs xch_homedog_fade) | L |

### nba_badteams_under: 13 replay triggers, 9 filled, 4 missed (rule drift / input 3, filter 1)

| Start (UTC) | Game | Cause | Detail | Result |
|---|---|---|---|---|
| 2026-11-09T02:00Z | NO @ LAC | rule drift / input | definition changed 11/14 to Bet Labs 1799442 exactly (home win% 0-40 with 8+ games, visitor 30-45%); before that it was visitor margin -7 to -2 and home win% at home under 40%, which this game did not meet | L |
| 2026-11-12T02:00Z | ORL @ UTAH | rule drift / input | definition changed 11/14 to Bet Labs 1799442 exactly (home win% 0-40 with 8+ games, visitor 30-45%); before that it was visitor margin -7 to -2 and home win% at home under 40%, which this game did not meet | L |
| 2026-11-13T02:00Z | CHA @ PHX | rule drift / input | definition changed 11/14 to Bet Labs 1799442 exactly (home win% 0-40 with 8+ games, visitor 30-45%); before that it was visitor margin -7 to -2 and home win% at home under 40%, which this game did not meet | W |
| 2026-12-01T00:00Z | WSH @ CHA | filter | flagged, then voided: Untracked: systems conflict (nba_badteams_under vs nba_roadtrip_over) | L |

### nba_1h_under_hot_over: 18 replay triggers, 6 filled, 12 missed (before the rule existed 11, rule drift / input 1)

| Start (UTC) | Game | Cause | Detail | Result |
|---|---|---|---|---|
| 2026-10-23T23:00Z | ATL @ CHA | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-23T23:00Z | DAL @ IND | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-24T00:00Z | DET @ MIA | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-24T01:30Z | HOU @ SA | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-24T01:30Z | NO @ UTAH | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-24T23:30Z | MIL @ PHI | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-25T01:00Z | NO @ DEN | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-25T23:30Z | DET @ PHI | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-29T00:00Z | HOU @ MIL | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-29T02:30Z | LAL @ LAC | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-30T00:00Z | SAC @ NO | before the rule existed | the engine first fired nba_1h_under_hot_over at 2026-10-30T08:16:30Z |  |
| 2026-10-31T00:00Z | HOU @ DAL | rule drift / input | the engine never showed this trigger before the start (definition or season log differed at run time); see per-row note |  |

