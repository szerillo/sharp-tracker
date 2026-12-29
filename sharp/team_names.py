"""Odds API team name -> ESPN team name (12/17, Sean: "Los Angeles Clippers" vs ESPN "LA Clippers" left live prop rows ungraded).

ESPN ids are found by matching the Odds API's home / away names to data/<sport>/schedule.json (ESPN displayName). Where the two spell a team
differently the row never gets an ESPN id and is never graded. Surveyed 12/17 over every Odds API name in the archive (NBA 2023-26,
NHL, NFL, CBB, CFB) and the live logs against ESPN's schedule + full team lists: NHL and NFL have no mismatch; NBA only the Clippers;
CBB 82 names ('Michigan St' vs 'Michigan State', 'UMKC' vs 'Kansas City', ...); CFB 17. Explicit table, reviewed by hand, pinned by a test.
espn_name(sp, name) returns the normalised (sharp.props_test.nm) ESPN spelling for an Odds API name (or the name itself)."""

ODDS_TO_ESPN = {
    'nba': {
        'Los Angeles Clippers': 'LA Clippers'
    },
    'cbb': {
        'Alabama St Hornets': 'Alabama State Hornets',
        'Albany Great Danes': 'UAlbany Great Danes',
        'Alcorn St Braves': 'Alcorn State Braves',
        'American Eagles': 'American University Eagles',
        'Appalachian St Mountaineers': 'App State Mountaineers',
        'Arizona St Sun Devils': 'Arizona State Sun Devils',
        'Arkansas St Red Wolves': 'Arkansas State Red Wolves',
        'Arkansas-Little Rock Trojans': 'Little Rock Trojans',
        'Army Knights': 'Army Black Knights',
        'Boston Univ. Terriers': 'Boston University Terriers',
        'CSU Bakersfield Roadrunners': 'Cal State Bakersfield Roadrunners',
        'CSU Fullerton Titans': 'Cal State Fullerton Titans',
        'CSU Northridge Matadors': 'Cal State Northridge Matadors',
        'Cal Baptist Lancers': 'California Baptist Lancers',
        'Central Connecticut St Blue Devils': 'Central Connecticut Blue Devils',
        'Chicago St Cougars': 'Chicago State Cougars',
        'Cleveland St Vikings': 'Cleveland State Vikings',
        'Colorado St Rams': 'Colorado State Rams',
        'Coppin St Eagles': 'Coppin State Eagles',
        'Delaware St Hornets': 'Delaware State Hornets',
        'East Tennessee St Buccaneers': 'East Tennessee State Buccaneers',
        "Florida Int'l Golden Panthers": 'Florida International Panthers',
        'Florida St Seminoles': 'Florida State Seminoles',
        'Fort Wayne Mastodons': 'Purdue Fort Wayne Mastodons',
        'Fresno St Bulldogs': 'Fresno State Bulldogs',
        'GW Revolutionaries': 'George Washington Revolutionaries',
        'Gardner-Webb Bulldogs': "Gardner-Webb Runnin' Bulldogs",
        'George Washington Colonials': 'George Washington Revolutionaries',
        'Georgia St Panthers': 'Georgia State Panthers',
        'Grambling St Tigers': 'Grambling Tigers',
        'Grand Canyon Antelopes': 'Grand Canyon Lopes',
        'Houston Baptist Huskies': 'Houston Christian Huskies',
        'IUPUI Jaguars': 'IU Indianapolis Jaguars',
        'Illinois St Redbirds': 'Illinois State Redbirds',
        'Indiana St Sycamores': 'Indiana State Sycamores',
        'Jackson St Tigers': 'Jackson State Tigers',
        'Jacksonville St Gamecocks': 'Jacksonville State Gamecocks',
        'Kansas St Wildcats': 'Kansas State Wildcats',
        'Kennesaw St Owls': 'Kennesaw State Owls',
        'LIU Sharks': 'Long Island University Sharks',
        'Long Beach St 49ers': 'Long Beach State Beach',
        'Loyola (Chi) Ramblers': 'Loyola Chicago Ramblers',
        'Loyola (MD) Greyhounds': 'Loyola Maryland Greyhounds',
        'Michigan St Spartans': 'Michigan State Spartans',
        'Miss Valley St Delta Devils': 'Mississippi Valley State Delta Devils',
        'Mississippi St Bulldogs': 'Mississippi State Bulldogs',
        'Missouri St Bears': 'Missouri State Bears',
        'Montana St Bobcats': 'Montana State Bobcats',
        'Morehead St Eagles': 'Morehead State Eagles',
        'Morgan St Bears': 'Morgan State Bears',
        "Mt. St. Mary's Mountaineers": "Mount St. Mary's Mountaineers",
        'Murray St Racers': 'Murray State Racers',
        'N Colorado Bears': 'Northern Colorado Bears',
        'New Mexico St Aggies': 'New Mexico State Aggies',
        'New Orleans Privateers': 'LSU New Orleans Privateers',
        'Nicholls St Colonels': 'Nicholls Colonels',
        'Norfolk St Spartans': 'Norfolk State Spartans',
        'North Dakota St Bison': 'North Dakota State Bison',
        'Northwestern St Demons': 'Northwestern State Demons',
        'Oklahoma St Cowboys': 'Oklahoma State Cowboys',
        'Oregon St Beavers': 'Oregon State Beavers',
        'Portland St Vikings': 'Portland State Vikings',
        'Prairie View Panthers': 'Prairie View A&M Panthers',
        'SE Missouri St Redhawks': 'Southeast Missouri State Redhawks',
        'Sacramento St Hornets': 'Sacramento State Hornets',
        'Sam Houston St Bearkats': 'Sam Houston Bearkats',
        'San Diego St Aztecs': 'San Diego State Aztecs',
        'San José St Spartans': 'San José State Spartans',
        'Seattle Redhawks': 'Seattle U Redhawks',
        'South Carolina St Bulldogs': 'South Carolina State Bulldogs',
        'South Dakota St Jackrabbits': 'South Dakota State Jackrabbits',
        'St. Francis (PA) Red Flash': 'Saint Francis Red Flash',
        'St. Thomas (MN) Tommies': 'St. Thomas Tommies',
        'Tenn-Martin Skyhawks': 'UT Martin Skyhawks',
        'Tennessee St Tigers': 'Tennessee State Tigers',
        'Texas A&M-CC Islanders': 'Texas A&M-Corpus Christi Islanders',
        'Texas A&M-Commerce Lions': 'East Texas A&M Lions',
        'UMKC Kangaroos': 'Kansas City Roos',
        'Washington St Cougars': 'Washington State Cougars',
        'Wichita St Shockers': 'Wichita State Shockers',
        'Wright St Raiders': 'Wright State Raiders',
        'Youngstown St Penguins': 'Youngstown State Penguins'
    },
    'cfb': {
        'Albany': 'UAlbany Great Danes',
        'Appalachian State Mountaineers': 'App State Mountaineers',
        'Citadel Bulldogs': 'The Citadel Bulldogs',
        'Grambling State Tigers': 'Grambling Tigers',
        'Houston Baptist Huskies': 'Houston Christian Huskies',
        'LIU Sharks': 'Long Island University Sharks',
        'McNeese State Cowboys': 'McNeese Cowboys',
        'Nicholls State Colonels': 'Nicholls Colonels',
        'Sam Houston State Bearkats': 'Sam Houston Bearkats',
        'Southeastern Louisiana Lions': 'SE Louisiana Lions',
        'Southern Mississippi Golden Eagles': 'Southern Miss Golden Eagles',
        'Southern University Jaguars': 'Southern Jaguars',
        'St. Francis (PA) Red Flash': 'Saint Francis Red Flash',
        'Texas A&M-Commerce Lions': 'East Texas A&M Lions',
        'UMass Minutemen': 'Massachusetts Minutemen',
        'William and Mary Tribe': 'William & Mary Tribe',
        'Youngstown St Penguins': 'Youngstown State Penguins'
    }
}

def espn_name(sp, name, norm=None):
    """Normalised name to compare with norm(ESPN displayName). norm = the caller's own normaliser (default sharp.props_test.nm), so a name
    outside the table compares exactly as before. Safe on ESPN names too (they are not keys of the table)."""
    from sharp.props_test import nm
    norm = norm or nm
    t = ODDS_TO_ESPN.get(sp, {}).get(name) or next((v for k, v in ODDS_TO_ESPN.get(sp, {}).items() if nm(k) == nm(name)), None)
    return norm(t) if t else norm(name)
