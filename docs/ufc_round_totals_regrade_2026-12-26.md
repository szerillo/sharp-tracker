# UFC round totals regraded, December 26, 2026

20 of the 26 UFC round totals graded before today were wrong. The grader added the 1/0 winner flags (always 1) instead of
counting the rounds fought, so every under won and every over lost. It now counts rounds (`sharp/settle.py`, `game_total`).

- 11 wins became losses and 9 losses became wins. The other 6 were already right.
- All 20 are watch signals ("sharp move"), size 0. None is in the public record, in a lane's record or a bet we placed. They did count in the side tables below.
- Each was checked against ESPN's round, clock and method of finish. No finish was close to its line.

Tables that included them, on the bet log built 2026-12-26T08:55:15Z:

| Table | Before | After |
|---|---|---|
| Sharp move watch signal (`watch_kinds`) | 638-573, +2.3% | 640-571, +2.5% |
| Rest or take, watch signals, all at the flag price | 3,377 wins of 6,453, -0.8% | 3,379 wins, -0.7% |
| Rest or take, everything, all at the flag price | 5,342 wins of 10,155, -0.8% | 5,344 wins, -0.8% |
| UFC totals watch summary | 14-12 | 12-14 |
| `signal_grade.json`, move, totals | 228-173-8 | 226-175-8 |

These counts cover the regrade only. The 35 older UFC rows graded for the first time by the backfill move them again.
The weekly checkpoints from November 9 to December 21 and `docs/research/JOINT_SIGNALS_2026-12-05.md` were written with the old
grades and are left as they were.

| Date (UTC) | Fight ID | Fight | Bet | Finish | Was | Now |
|---|---|---|---|---|---|---|
| 2026-11-07 | 401911642 | Ollie Schmid @ Keiichiro Nakamura | under 1.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-07 | 401928115 | Gabriella Fernandes @ Karine Silva | under 2.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-07 | 401928117 | Wellington Turman @ Seokhyeon Ko | over 1.5 | Decision - Unanimous, round 3 5:00 | loss | win |
| 2026-11-07 | 401932011 | Andre Petroski @ Mantas Kondratavičius | under 1.5 | KO/TKO, round 2 4:39 | win | loss |
| 2026-11-07 | 401932716 | Thomas Petersen @ Gabriel Lorenço | under 1.5 | KO/TKO, round 3 4:47 | win | loss |
| 2026-11-14 | 401931774 | Melquizael Costa @ Jared Gordon | under 2.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-21 | 401927852 | Tallison Teixeira @ Shamil Gaziev | under 1.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-21 | 401927854 | Santiago Luna @ Aleksandre Topuria | under 2.5 | Decision - Split, round 3 5:00 | win | loss |
| 2026-11-21 | 401927856 | Alessandro Costa @ Amir Albazi | under 2.5 | Submission, round 3 4:34 | win | loss |
| 2026-11-21 | 401934355 | Dom Mar Fan @ Nikolas Motta | under 2.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-21 | 401922278 | Brian Ortega @ Dan Hooker | under 2.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-11-21 | 401927851 | Ikram Aliskerov @ Jared Cannonier | over 2.5 | Decision - Unanimous, round 3 5:00 | loss | win |
| 2026-12-05 | 401933602 | Ivan Gnizditskiy @ Uran Satybaldiev | over 1.5 | KO/TKO, round 2 4:03 | loss | win |
| 2026-12-05 | 401933603 | JunYong Park @ Marco Tulio | over 2.5 | Decision - Split, round 3 5:00 | loss | win |
| 2026-12-05 | 401933605 | Matthieu Letho Duclos @ Modestino Rodrigues | under 1.5 | Decision - Unanimous, round 3 5:00 | win | loss |
| 2026-12-05 | 401936473 | Elves Brener @ Mateusz Rębecki | over 1.5 | KO/TKO, round 2 4:01 | loss | win |
| 2026-12-05 | 401937586 | Robert Bryczek @ Anvarbek Daniyalbekov | over 1.5 | Decision - Unanimous, round 3 5:00 | loss | win |
| 2026-12-05 | 401933598 | Islam Dulatov @ Levan Chokheli | over 1.5 | Decision - Split, round 3 5:00 | loss | win |
| 2026-12-05 | 401936244 | Gabriel Santos @ Luke Riley | over 2.5 | Decision - Unanimous, round 3 5:00 | loss | win |
| 2026-12-12 | 401938971 | Shanelle Dyer @ Angela Hill | over 2.5 | Decision - Unanimous, round 3 5:00 | loss | win |
