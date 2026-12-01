"""스타1/브루드워 고정 데이터 표 (ID → 이름, 트리거 정의).

이름은 맵 에디터(StarEdit/SCMDraft)의 영문 표기를 따르고, 기획서에서 쓰기 쉽게
일부는 한국어 별칭(KO)을 함께 둡니다.
"""

UNITS = [
    "Terran Marine", "Terran Ghost", "Terran Vulture", "Terran Goliath", "Goliath Turret",
    "Terran Siege Tank (Tank Mode)", "Tank Turret (Tank Mode)", "Terran SCV", "Terran Wraith",
    "Terran Science Vessel", "Gui Montag (Firebat)", "Terran Dropship", "Terran Battlecruiser",
    "Spider Mine", "Nuclear Missile", "Terran Civilian", "Sarah Kerrigan (Ghost)",
    "Alan Schezar (Goliath)", "Alan Schezar Turret", "Jim Raynor (Vulture)", "Jim Raynor (Marine)",
    "Tom Kazansky (Wraith)", "Magellan (Science Vessel)", "Edmund Duke (Tank Mode)",
    "Edmund Duke Turret (Tank Mode)", "Edmund Duke (Siege Mode)", "Edmund Duke Turret (Siege Mode)",
    "Arcturus Mengsk (Battlecruiser)", "Hyperion (Battlecruiser)", "Norad II (Battlecruiser)",
    "Terran Siege Tank (Siege Mode)", "Tank Turret (Siege Mode)", "Terran Firebat", "Scanner Sweep",
    "Terran Medic", "Zerg Larva", "Zerg Egg", "Zerg Zergling", "Zerg Hydralisk", "Zerg Ultralisk",
    "Zerg Broodling", "Zerg Drone", "Zerg Overlord", "Zerg Mutalisk", "Zerg Guardian", "Zerg Queen",
    "Zerg Defiler", "Zerg Scourge", "Torrasque (Ultralisk)", "Matriarch (Queen)", "Infested Terran",
    "Infested Kerrigan (Infested Terran)", "Unclean One (Defiler)", "Hunter Killer (Hydralisk)",
    "Devouring One (Zergling)", "Kukulza (Mutalisk)", "Kukulza (Guardian)", "Yggdrasill (Overlord)",
    "Terran Valkyrie", "Mutalisk Cocoon", "Protoss Corsair", "Protoss Dark Templar", "Zerg Devourer",
    "Protoss Dark Archon", "Protoss Probe", "Protoss Zealot", "Protoss Dragoon",
    "Protoss High Templar", "Protoss Archon", "Protoss Shuttle", "Protoss Scout", "Protoss Arbiter",
    "Protoss Carrier", "Protoss Interceptor", "Protoss Dark Templar (Hero)", "Zeratul (Dark Templar)",
    "Tassadar/Zeratul (Archon)", "Fenix (Zealot)", "Fenix (Dragoon)", "Tassadar (Templar)",
    "Mojo (Scout)", "Warbringer (Reaver)", "Gantrithor (Carrier)", "Protoss Reaver",
    "Protoss Observer", "Protoss Scarab", "Danimoth (Arbiter)", "Aldaris (Templar)",
    "Artanis (Scout)", "Rhynadon (Badlands Critter)", "Bengalaas (Jungle Critter)",
    "Cargo Ship (Unused)", "Mercenary Gunship (Unused)", "Scantid (Desert Critter)",
    "Kakaru (Twilight Critter)", "Ragnasaur (Ashworld Critter)", "Ursadon (Ice World Critter)",
    "Lurker Egg", "Raszagal (Corsair)", "Samir Duran (Ghost)", "Alexei Stukov (Ghost)",
    "Map Revealer", "Gerard DuGalle (BattleCruiser)", "Zerg Lurker", "Infested Duran",
    "Disruption Web", "Terran Command Center", "Terran Comsat Station", "Terran Nuclear Silo",
    "Terran Supply Depot", "Terran Refinery", "Terran Barracks", "Terran Academy",
    "Terran Factory", "Terran Starport", "Terran Control Tower", "Terran Science Facility",
    "Terran Covert Ops", "Terran Physics Lab", "Starbase (Unused)", "Terran Machine Shop",
    "Repair Bay (Unused)", "Terran Engineering Bay", "Terran Armory", "Terran Missile Turret",
    "Terran Bunker", "Norad II (Crashed Battlecruiser)", "Ion Cannon", "Uraj Crystal",
    "Khalis Crystal", "Infested Command Center", "Zerg Hatchery", "Zerg Lair", "Zerg Hive",
    "Zerg Nydus Canal", "Zerg Hydralisk Den", "Zerg Defiler Mound", "Zerg Greater Spire",
    "Zerg Queen's Nest", "Zerg Evolution Chamber", "Zerg Ultralisk Cavern", "Zerg Spire",
    "Zerg Spawning Pool", "Zerg Creep Colony", "Zerg Spore Colony", "Unused Zerg Building",
    "Zerg Sunken Colony", "Zerg Overmind (With Shell)", "Zerg Overmind", "Zerg Extractor",
    "Mature Chrysalis", "Zerg Cerebrate", "Zerg Cerebrate Daggoth", "Unused Zerg Building 5",
    "Protoss Nexus", "Protoss Robotics Facility", "Protoss Pylon", "Protoss Assimilator",
    "Unused Protoss Building", "Protoss Observatory", "Protoss Gateway", "Unused Protoss Building 2",
    "Protoss Photon Cannon", "Protoss Citadel of Adun", "Protoss Cybernetics Core",
    "Protoss Templar Archives", "Protoss Forge", "Protoss Stargate", "Stasis Cell/Prison",
    "Protoss Fleet Beacon", "Protoss Arbiter Tribunal", "Protoss Robotics Support Bay",
    "Protoss Shield Battery", "Khaydarin Crystal Formation", "Protoss Temple", "Xel'Naga Temple",
    "Mineral Field (Type 1)", "Mineral Field (Type 2)", "Mineral Field (Type 3)", "Cave (Unused)",
    "Cave-in (Unused)", "Cantina (Unused)", "Mining Platform (Unused)",
    "Independent Command Center (Unused)", "Independent Starport (Unused)",
    "Independent Jump Gate (Unused)", "Ruins (Unused)", "Khaydarin Crystal Formation (Unused)",
    "Vespene Geyser", "Warp Gate", "Psi Disrupter", "Zerg Marker", "Terran Marker",
    "Protoss Marker", "Zerg Beacon", "Terran Beacon", "Protoss Beacon", "Zerg Flag Beacon",
    "Terran Flag Beacon", "Protoss Flag Beacon", "Power Generator", "Overmind Cocoon",
    "Dark Swarm", "Floor Missile Trap", "Floor Hatch (Unused)", "Left Upper Level Door",
    "Right Upper Level Door", "Left Pit Door", "Right Pit Door", "Floor Gun Trap",
    "Left Wall Missile Trap", "Left Wall Flame Trap", "Right Wall Missile Trap",
    "Right Wall Flame Trap", "Start Location", "Flag", "Young Chrysalis", "Psi Emitter",
    "Data Disc", "Khaydarin Crystal", "Mineral Cluster Type 1", "Mineral Cluster Type 2",
    "Protoss Vespene Gas Orb Type 1", "Protoss Vespene Gas Orb Type 2",
    "Zerg Vespene Gas Sac Type 1", "Zerg Vespene Gas Sac Type 2",
    "Terran Vespene Gas Tank Type 1", "Terran Vespene Gas Tank Type 2",
    # 228~ : 트리거 전용 묶음
    "None", "Any unit", "Men", "Buildings", "Factories",
]
assert len(UNITS) == 233

# 원작 기본 능력치(참고용): 체력, 보호막, 방어력, 미네랄, 가스
# 맵이 '기본값 사용'으로 둔 유닛을 기획서에 적을 때만 씁니다.
DEFAULT_STATS = {
    0: (40, 0, 0, 50, 0), 1: (45, 0, 0, 25, 75), 2: (80, 0, 0, 75, 0), 3: (125, 0, 1, 100, 50),
    5: (150, 0, 1, 150, 100), 7: (60, 0, 0, 50, 0), 8: (120, 0, 0, 150, 100),
    9: (200, 0, 1, 100, 225), 11: (150, 0, 1, 100, 100), 12: (500, 0, 3, 400, 300),
    30: (150, 0, 1, 150, 100), 32: (50, 0, 1, 50, 25), 34: (60, 0, 1, 50, 25),
    37: (35, 0, 0, 50, 0), 38: (80, 0, 0, 75, 25), 39: (400, 0, 1, 200, 200), 41: (40, 0, 0, 50, 0),
    42: (200, 0, 0, 100, 0), 43: (120, 0, 0, 100, 100), 44: (150, 0, 2, 50, 100),
    45: (120, 0, 0, 100, 100), 46: (80, 0, 1, 50, 150), 47: (25, 0, 0, 25, 75),
    50: (60, 0, 0, 100, 50), 58: (200, 0, 2, 250, 125), 60: (100, 80, 1, 150, 100),
    61: (80, 40, 1, 125, 100), 62: (250, 0, 2, 150, 50), 63: (25, 200, 1, 0, 0),
    64: (20, 20, 0, 50, 0), 65: (100, 60, 1, 100, 0), 66: (100, 80, 1, 125, 50),
    67: (40, 40, 0, 50, 150), 68: (10, 350, 0, 0, 0), 69: (80, 60, 1, 200, 0),
    70: (150, 100, 0, 275, 125), 71: (200, 150, 1, 100, 350), 72: (300, 150, 4, 350, 250),
    83: (100, 80, 0, 200, 100), 84: (40, 20, 0, 25, 75), 103: (125, 0, 1, 50, 100),
}

# 유닛 → (지상 무기, 공중 무기). None = 없음. 원작 units.dat 기준 주요 유닛만.
UNIT_WEAPONS = {
    0: (0, 0), 1: (2, 2), 2: (4, None), 3: (7, 8), 5: (11, None), 7: (13, None), 8: (15, 16),
    10: (26, None), 12: (19, 20), 16: (3, 3), 17: (9, 10), 19: (5, None), 20: (1, 1),
    21: (17, 18), 23: (12, None), 25: (28, None), 27: (21, 22), 28: (23, 24), 29: (21, 22),
    30: (27, None), 32: (25, None), 37: (35, None), 38: (38, 38), 39: (40, None), 40: (42, None),
    41: (43, None), 43: (48, 48), 44: (46, None), 47: (None, 55), 48: (41, None), 50: (54, None),
    51: (37, None), 53: (39, 39), 54: (36, None), 55: (49, 49), 56: (47, None), 58: (None, 103),
    60: (None, 100), 61: (111, None), 62: (None, 104), 64: (63, None), 65: (64, None),
    66: (66, 66), 68: (70, 70), 70: (73, 74), 71: (77, 77), 74: (86, None), 75: (85, None),
    76: (71, 71), 77: (65, None), 78: (67, 67), 79: (69, None), 80: (75, 76), 86: (78, 78),
    88: (114, 115), 99: (112, 112), 100: (116, 116), 102: (21, 22), 103: (109, None),
    104: (113, 113), 124: (None, 29), 144: (None, 52), 146: (53, None), 162: (80, 81),
}

WEAPONS = [
    "Gauss Rifle (Normal)", "Gauss Rifle (Jim Raynor-Marine)", "C-10 Concussion Rifle (Normal)",
    "C-10 Concussion Rifle (Sarah Kerrigan)", "Fragmentation Grenade (Normal)",
    "Fragmentation Grenade (Jim Raynor-Vulture)", "Spider Mines", "Twin Autocannons (Normal)",
    "Hellfire Missile Pack (Normal)", "Twin Autocannons (Alan Schezar)",
    "Hellfire Missile Pack (Alan Schezar)", "Arclite Cannon (Normal)",
    "Arclite Cannon (Edmund Duke)", "Fusion Cutter", "Fusion Cutter (Harvest)",
    "Gemini Missiles (Normal)", "Burst Lasers (Normal)", "Gemini Missiles (Tom Kazansky)",
    "Burst Lasers (Tom Kazansky)", "ATS Laser Battery (Normal)", "ATA Laser Battery (Normal)",
    "ATS Laser Battery (Norad II+Mengsk+DuGalle)", "ATA Laser Battery (Norad II+Mengsk+DuGalle)",
    "ATS Laser Battery (Hyperion)", "ATA Laser Battery (Hyperion)", "Flame Thrower (Normal)",
    "Flame Thrower (Gui Montag)", "Arclite Shock Cannon (Normal)",
    "Arclite Shock Cannon (Edmund Duke)", "Longbolt Missile", "Yamato Gun", "Nuclear Strike",
    "Lockdown", "EMP Shockwave", "Irradiate", "Claws (Normal)", "Claws (Devouring One)",
    "Claws (Infested Kerrigan)", "Needle Spines (Normal)", "Needle Spines (Hunter Killer)",
    "Kaiser Blades (Normal)", "Kaiser Blades (Torrasque)", "Toxic Spores (Broodling)", "Spines",
    "Spines (Harvest)", "Acid Spray (Unused)", "Acid Spore (Normal)",
    "Acid Spore (Kukulza-Guardian)", "Glave Wurm (Normal)", "Glave Wurm (Kukulza-Mutalisk)",
    "Venom (Unused-Defiler)", "Venom (Unused-Defiler Hero)", "Seeker Spores",
    "Subterranean Tentacle", "Suicide (Infested Terran)", "Suicide (Scourge)", "Parasite",
    "Spawn Broodlings", "Ensnare", "Dark Swarm", "Plague", "Consume", "Particle Beam",
    "Particle Beam (Harvest)", "Psi Blades (Normal)", "Psi Blades (Fenix-Zealot)",
    "Phase Disruptor (Normal)", "Phase Disruptor (Fenix-Dragoon)", "Psi Assault (Normal)",
    "Psi Assault (Tassadar+Aldaris)", "Psionic Shockwave (Normal)",
    "Psionic Shockwave (Tassadar/Zeratul Archon)", "Unknown72", "Dual Photon Blasters (Normal)",
    "Anti-matter Missiles (Normal)", "Dual Photon Blasters (Mojo)", "Anti-matter Missiles (Mojo)",
    "Phase Disruptor Cannon (Normal)", "Phase Disruptor Cannon (Danimoth)", "Pulse Cannon",
    "STS Photon Cannon", "STA Photon Cannon", "Scarab", "Stasis Field", "Psionic Storm",
    "Warp Blades (Zeratul)", "Warp Blades (Dark Templar Hero)", "Missiles (Unused)",
    "Laser Battery1 (Unused)", "Tormentor Missiles (Unused)", "Bombs (Unused)",
    "Raider Gun (Unused)", "Laser Battery2 (Unused)", "Laser Battery3 (Unused)",
    "Dual Photon Blasters (Unused)", "Flechette Grenade (Unused)", "Twin Autocannons (Floor Trap)",
    "Hellfire Missile Pack (Wall Trap)", "Flame Thrower (Wall Trap)",
    "Hellfire Missile Pack (Floor Trap)", "Neutron Flare", "Disruption Web", "Restoration",
    "Halo Rockets", "Corrosive Acid", "Mind Control", "Feedback", "Optical Flare", "Maelstrom",
    "Subterranean Spines", "Gauss Rifle0 (Unused)", "Warp Blades (Normal)",
    "C-10 Concussion Rifle (Samir Duran)", "C-10 Concussion Rifle (Infested Duran)",
    "Dual Photon Blasters (Artanis)", "Anti-matter Missiles (Artanis)",
    "C-10 Concussion Rifle (Alexei Stukov)",
] + [f"Unused Weapon {i}" for i in range(117, 130)]

UPGRADES = [
    "Terran Infantry Armor", "Terran Vehicle Plating", "Terran Ship Plating", "Zerg Carapace",
    "Zerg Flyer Carapace", "Protoss Ground Armor", "Protoss Air Armor", "Terran Infantry Weapons",
    "Terran Vehicle Weapons", "Terran Ship Weapons", "Zerg Melee Attacks", "Zerg Missile Attacks",
    "Zerg Flyer Attacks", "Protoss Ground Weapons", "Protoss Air Weapons", "Protoss Plasma Shields",
    "U-238 Shells (Marine Range)", "Ion Thrusters (Vulture Speed)", "Burst Lasers (Unused)",
    "Titan Reactor (Science Vessel Energy)", "Ocular Implants (Ghost Sight)",
    "Moebius Reactor (Ghost Energy)", "Apollo Reactor (Wraith Energy)",
    "Colossus Reactor (Battlecruiser Energy)", "Ventral Sacs (Overlord Transport)",
    "Antennae (Overlord Sight)", "Pneumatized Carapace (Overlord Speed)",
    "Metabolic Boost (Zergling Speed)", "Adrenal Glands (Zergling Attack Speed)",
    "Muscular Augments (Hydralisk Speed)", "Grooved Spines (Hydralisk Range)",
    "Gamete Meiosis (Queen Energy)", "Metasynaptic Node (Defiler Energy)",
    "Singularity Charge (Dragoon Range)", "Leg Enhancements (Zealot Speed)",
    "Scarab Damage", "Reaver Capacity", "Gravitic Drive (Shuttle Speed)",
    "Sensor Array (Observer Sight)", "Gravitic Boosters (Observer Speed)",
    "Khaydarin Amulet (Templar Energy)", "Apial Sensors (Scout Sight)",
    "Gravitic Thrusters (Scout Speed)", "Carrier Capacity", "Khaydarin Core (Arbiter Energy)",
    "Unused Upgrade 45", "Unused Upgrade 46", "Argus Jewel (Corsair Energy)",
    "Unused Upgrade 48", "Argus Talisman (Dark Archon Energy)", "Unused Upgrade 50",
    "Caduceus Reactor (Medic Energy)", "Chitinous Plating (Ultralisk Armor)",
    "Anabolic Synthesis (Ultralisk Speed)", "Charon Boosters (Goliath Range)",
] + [f"Unused Upgrade {i}" for i in range(55, 61)]

TECHS = [
    "Stim Packs", "Lockdown", "EMP Shockwave", "Spider Mines", "Scanner Sweep",
    "Tank Siege Mode", "Defensive Matrix", "Irradiate", "Yamato Gun",
    "Cloaking Field (Wraith)", "Personnel Cloaking (Ghost)", "Burrowing", "Infestation",
    "Spawn Broodlings", "Dark Swarm", "Plague", "Consume", "Ensnare", "Parasite",
    "Psionic Storm", "Hallucination", "Recall", "Stasis Field", "Archon Warp", "Restoration",
    "Disruption Web", "Unused Tech 26", "Mind Control", "Dark Archon Meld", "Feedback",
    "Optical Flare", "Maelstrom", "Lurker Aspect", "Unused Tech 33", "Healing",
] + [f"Unused Tech {i}" for i in range(35, 44)]

TILESETS = ["Badlands (황무지)", "Space Platform (우주 플랫폼)", "Installation (기지 내부)",
            "Ashworld (화산)", "Jungle (정글)", "Desert (사막)", "Arctic (얼음)", "Twilight (황혼)"]

OWNER_TYPES = {0: "비활성", 1: "컴퓨터(게임)", 2: "사람(점유)", 3: "구출 대상", 4: "사용 안 함",
               5: "컴퓨터", 6: "사람", 7: "중립", 8: "닫힘"}
RACES = {0: "저그", 1: "테란", 2: "프로토스", 3: "독립", 4: "중립", 5: "선택", 6: "무작위", 7: "비활성"}

PLAYER_GROUPS = (
    [f"Player {i}" for i in range(1, 13)]
    + ["None", "Current Player", "Foes", "Allies", "Neutral Players", "All Players",
       "Force 1", "Force 2", "Force 3", "Force 4", "Unused 1", "Unused 2", "Unused 3", "Unused 4",
       "Non Allied Victory Players"]
)

SCORE_TYPES = ["Total", "Units", "Buildings", "Units and buildings", "Kills", "Razings",
               "Kills and razings", "Custom"]
RESOURCE_TYPES = ["Ore", "Gas", "Ore and Gas"]
COMPARISON = {0: "at least", 1: "at most", 10: "exactly"}
MODIFIER = {7: "Set to", 8: "Add", 9: "Subtract"}
SWITCH_STATE = {2: "is set", 3: "is cleared"}
SWITCH_ACTION = {4: "Set", 5: "Clear", 6: "Toggle", 11: "Randomize"}
STATE_ACTION = {4: "Enable", 5: "Disable", 6: "Toggle"}
ORDERS = {0: "Move", 1: "Patrol", 2: "Attack"}
ALLIANCE = {0: "Enemy", 1: "Ally", 2: "Allied Victory"}

# 조건: (이름, 쓰는 칸)
CONDITIONS = {
    0: ("No Condition", ""), 1: ("Countdown Timer", "cmp num"), 2: ("Command", "player cmp num unit"),
    3: ("Bring", "player cmp num unit loc"), 4: ("Accumulate", "player cmp num res"),
    5: ("Kill", "player cmp num unit"), 6: ("Command the Most", "unit"),
    7: ("Commands the Most At", "unit loc"), 8: ("Most Kills", "unit"),
    9: ("Highest Score", "score"), 10: ("Most Resources", "res"), 11: ("Switch", "switch"),
    12: ("Elapsed Time", "cmp num"), 13: ("Mission Briefing", ""),
    14: ("Opponents", "player cmp num"), 15: ("Deaths", "player cmp num unit"),
    16: ("Command the Least", "unit"), 17: ("Command the Least At", "unit loc"),
    18: ("Least Kills", "unit"), 19: ("Lowest Score", "score"), 20: ("Least Resources", "res"),
    21: ("Score", "player score cmp num"), 22: ("Always", ""), 23: ("Never", ""),
}

ACTIONS = {
    0: "No Action", 1: "Victory", 2: "Defeat", 3: "Preserve Trigger", 4: "Wait", 5: "Pause Game",
    6: "Unpause Game", 7: "Transmission", 8: "Play WAV", 9: "Display Text Message",
    10: "Center View", 11: "Create Unit with Properties", 12: "Set Mission Objectives",
    13: "Set Switch", 14: "Set Countdown Timer", 15: "Run AI Script",
    16: "Run AI Script at Location", 17: "Leader Board (Control)",
    18: "Leader Board (Control at Location)", 19: "Leader Board (Resources)",
    20: "Leader Board (Kills)", 21: "Leader Board (Points)", 22: "Kill Unit",
    23: "Kill Unit at Location", 24: "Remove Unit", 25: "Remove Unit at Location",
    26: "Set Resources", 27: "Set Score", 28: "Minimap Ping", 29: "Talking Portrait",
    30: "Mute Unit Speech", 31: "Unmute Unit Speech", 32: "Leaderboard Computer Players",
    33: "Leaderboard Goal (Control)", 34: "Leaderboard Goal (Control at Location)",
    35: "Leaderboard Goal (Resources)", 36: "Leaderboard Goal (Kills)",
    37: "Leaderboard Goal (Points)", 38: "Move Location", 39: "Move Unit",
    40: "Leaderboard (Greed)", 41: "Set Next Scenario", 42: "Set Doodad State",
    43: "Set Invincibility", 44: "Create Unit", 45: "Set Deaths", 46: "Order", 47: "Comment",
    48: "Give Units to Player", 49: "Modify Unit Hit Points", 50: "Modify Unit Energy",
    51: "Modify Unit Shield Points", 52: "Modify Unit Resource Amount",
    53: "Modify Unit Hanger Count", 54: "Pause Timer", 55: "Unpause Timer", 56: "Draw",
    57: "Set Alliance Status", 58: "Disable Debug Mode", 59: "Enable Debug Mode",
}

# 이식할 때 쓰는 일반 개념 (엔진 중립)
ACTION_CONCEPT = {
    1: "게임 종료(승리)", 2: "게임 종료(패배)", 56: "게임 종료(무승부)", 3: "반복 실행",
    4: "지연", 7: "대사·연출", 8: "효과음", 9: "화면 메시지", 10: "카메라 이동", 12: "목표 UI",
    13: "불리언 변수", 14: "타이머", 11: "유닛 생성(속성 지정)", 44: "유닛 생성", 22: "유닛 제거(처치)",
    23: "유닛 제거(처치)", 24: "유닛 제거(삭제)", 25: "유닛 제거(삭제)", 26: "자원 변경",
    27: "점수 변경", 28: "미니맵 핑", 38: "영역 이동", 39: "순간이동", 43: "무적 설정",
    45: "정수 변수(데스 카운트)", 46: "AI 이동 명령", 48: "소유권 이전", 49: "체력 조정",
    50: "기력 조정", 51: "보호막 조정", 57: "동맹 설정", 15: "AI 스크립트", 16: "AI 스크립트",
    17: "순위표", 18: "순위표", 19: "순위표", 20: "순위표", 21: "순위표", 40: "순위표",
    33: "순위표", 34: "순위표", 35: "순위표", 36: "순위표", 37: "순위표", 32: "순위표",
    42: "지형 장치 상태", 29: "초상화", 5: "일시정지", 6: "일시정지 해제", 54: "타이머 정지",
    55: "타이머 재개", 41: "다음 맵", 47: "주석",
}
