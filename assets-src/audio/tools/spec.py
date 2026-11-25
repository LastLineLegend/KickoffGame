# What every car-ball sound is cut from. 's:' = a file under seeds/_sonniss (glob), 'f:' = a Freesound id
# under audio/raw/freesound. Times are seconds in the source. Chosen by measuring, not by ear.


def L(src, a, b, **kw):
    d = dict(src=src, a=a, b=b)
    d.update(kw)
    return d


ALFA_N = 's:2017/Pole Position - Alfa Romeo 4C 2016/Alfa_Romeo_159_SW_t1_onboard_startup_idle_blip_steadies_shutdown_Engine_1.wav'
ALFA_L = 's:2016/Pole Position Production - Alfa Romeo 159 Sportwagon 2010/Alfa_Romeo_159_SW_t2_onboard_driving_steady_rpms_Engine_Intake.wav'
P911 = 's:2016/Pole Position Production - Porsche 911 SC 1981/Porsche_911_SC_-81_t5_onboard_driving_constant_rpms_exhausts.wav'
SKID4 = 's:2018/Pole Position - Skids & Screeches Tarmac/Skids_Tarmac_t4_exterior_skidding_in_circles_MKH8060_stand.wav'
SKID3 = 's:2018/Pole Position - Skids & Screeches Tarmac/Skids_Tarmac_t3_exterior_skidding_wet_tires_CSS5_handheld.wav'
WHEEL = 's:2018/FLYSOUND - Land Rover Defender/LD2209 Land Rover Defender WHEEL various medium passes.wav'
BURNER = 's:2017/Digital Rain Lab - Driving Forces/Gas Burner Stereo 4.wav'
RCJET = 's:2019/Pole Position - RC Jet/RC_Jet_Viggen_AJ36_t1_*.wav'
PULSE = 's:2020/Pole Position - The Pulse Jet Snowmobile/Pulse Jet Snowmobile, t1,*.wav'
TRUCKHORN = 's:2018/Pole Position - Chevrolet Silverado 2012 Tow Truck/chevrolet_silverado_tow_truck_t24_*.wav'
BOATHORN = 's:2019/Pole Position - Narrowboat Gardner 4LW 1960/narrowboat_t23_var_sfx_horn_various_XY_RSM191.wav'
TORCH = 's:2018/Soundrangers - Whooshes And Transitions/torch_whoosh_20.wav'
F16 = 's:2019/Airborne Sound - Jet Fighter Maneuvers/Jet,Fighter,F-16,*.wav'
BLAST17 = 's:2018/Lukas Tvrdon - Distant Blast/Distant Blast 17.wav'
BLAST26 = 's:2018/Lukas Tvrdon - Distant Blast/Distant Blast 26.wav'
NAIL = 's:2017/Fascinated Sound - Scene Shop Tool Box/Impact Nail Gun 01*.wav'
AIRSPURT = 's:2017/Fascinated Sound - Scene Shop Tool Box/Compressed Air 06*.wav'
AIRREL = 's:2019/Airborne Sound - Tools/Air Compressor,*Air Release,x2.wav'
PASS = 's:2016/Stuart Duffield - Soccer SFX/Ball_Pass_03.wav'
PUNCH = 's:2016/Stuart Duffield - Soccer SFX/Keeper_Punch_01.wav'
ADBOARD = 's:2016/Stuart Duffield - Soccer SFX/Ball_Ad_Board_Metal.wav'
NET = 's:2016/Stuart Duffield - Soccer SFX/Ball_Net_01.wav'
KB = 's:2019/TheWorkRoom Audio Post - Ball bounces/KB005.wav'
BACKBOARD = 's:2017/Sound Ex Machina -  BASKETBALL GAME ULTRA/Basketball street game - Basketball hits backboard*.wav'
W_CLOTH = 's:2016/SoundBits -  Just Whoosh 3 - Whoosh Essentials/Whoosh_Cloth_Leather_Fight_174.wav'
W_ROD = 's:2016/SoundBits -  Just Whoosh 3 - Whoosh Essentials/Whoosh_Rod_Pole_022.wav'
W_TEX = 's:2018/Soundrangers - Whooshes And Transitions/texture_whoosh_02_fast_02.wav'
W_SWIRL = 's:2015/Mechanical Wave - Hits Whoosh/Action Swirl Whoosh_HW 04.wav'
W_MORPH = 's:2018/Soundrangers - Whooshes And Transitions/morph_whoosh_13.wav'
DROP36 = 's:2020/Pole Position - Car Destruction/Car_Destruction_Chassis_Impact_t36_*.wav'
DESIGN44 = 's:2020/Pole Position - Car Destruction/Car_Destruction_Designed_t44_Impacts_Interor.wav'
BF_DIRT = 's:2019/Red Libraries - Bodyfall/RL_bodyfall_Dirt_M4_Close_Stereo_Hard_Impact_10.wav'
BF_WOOD = 's:2019/Red Libraries - Bodyfall/RL_bodyfall_Wood_Rustic_M2_Distant_Mono_Soft_Impact_07.wav'
CA = 's:2015/Coll Anderson - Car Destruction/'
MDROP = CA + 'EFX EXT Metal Impact Drop 01 A.wav'
MSMASH = CA + 'EFX EXT Metal Impact Smash Move 07 B.M.wav'
SCRAPES = CA + 'EFX EXT Car Impacts and Scrapes 19 A.wav'
GLASS = CA + 'EFX EXT Shattered Glass Impact 10 A.wav'
MH199 = 's:2017/SoundBits - Just Impacts - Extension II/Metal_Hit_Crash_199.wav'
MH090 = 's:2017/SoundBits - Just Impacts - Extension II/Metal_Hit_Crash_090.wav'
MH004 = 's:2019/3maze - FINAL IMPACT/metal_hit_004.wav'
BOTTLE = 's:2019/3maze - FINAL IMPACT/glass_bottle_smash_005.wav'
GM = 's:2017/Gamemaster Audio -  Explosion Sound Pack/'
EXP8 = 's:2018/Olivier Girardot - Guns & Explosions/Explosion 8.wav'
MORTAR = 's:2015/Coll Anderson - Guns/EFX EXT Mortar Explosion 08.wav'
FIREWORK = 's:2016/Bombay Sonic - Fireworks/FIREWORKS_DR05_01.wav'
SUBHIT = 's:2019/344 Audio - Low Frequency Elements/Explosive Hit 10 Filtered, Low End.wav'
SIREN = 's:2018/Pole Position - Sherman M4A1 Medium Tank/Sherman_M4A1_t11_foley_siren_long_CMC6.wav'
SHOW1 = 's:2019/2496SoundEffects - Surround At The Show 1 5.1 - 2/'
SHOW2 = 's:2019/2496SoundEffects - Surround at the Show 2 5.1 - Stereo/'
SB = 's:2020/Sonic Bat - Soccer Stadium Ambience/'
BBALL = 's:2015/Sound Ex Machina - Basketball Game Pro/'
CHEERS13 = 's:2018/Soundrangers - Audience Reactions/audience_cheers_13.wav'
GAF = 's:2016/Game Audio Factory - GAFSFX03 - Small Crowds Outdoors/GAF SFX03 - Audience Reactions*.wav'
EBEEP = 's:2019/2496SoundEffects - Whoosh Pack 1/Whoosh Electronic Short Beep.wav'
SURGE = 's:2018/Gamemaster Audio - Magic and Spell Sounds/electric_surge_blast_04.wav'
PACC = 's:2019/Airborne Sound - Power Accents/Whoosh,Sound Design,Blast,Energy,Crispy,*.wav'
BEEPS = 's:2019/2496SoundEffects - Developer Toolkit Pack 1/App Button Beep Friendly.wav'
SWITCH = 's:2016/3maze -  Buttons and Switches/light_switch_019.wav'
KPOW = 's:2015/Kpow Sounds - UI SOUNDPACKS/'
SAMBA = 's:2018/The Chris Alan - Musical Oddities - Bells, Whistles, Horns, Percussion and More/WHISTLE SAMABA*.wav'
BUZZ = 's:2018/Airborne Sound - Beeps and Buzzers/Beep,Buzz,Clean,Tight,Mid,x3.wav'
EXBALL, BIGBALL, RUBBER = 'f:543466', 'f:264127', 'f:456318'
HORN_LONG, HORN_IND, HORN_CAN = 'f:64476', 'f:131930', 'f:705658'

ITEMS = []


def add(name, cat, purpose, layers, **kw):
    d = dict(name=name, cat=cat, purpose=purpose, layers=layers if isinstance(layers, list) else [layers])
    d.update(kw)
    ITEMS.append(d)


def loop(name, cat, purpose, layers, length, xf=0.3, **kw):
    add(name, cat, purpose, layers, loop=True, length=length, xf=xf, **kw)


# ---------------------------------------------------------------- engine
E = 'engine'
loop('engine_idle', E, 'Engine at idle. Engine-bay microphone, in neutral. Set A (idle/low/mid/high): crossfade by speed and pitch-shift between neighbours.', L(ALFA_N, 25.1, 29.5), 3.4, pitched=True)
loop('engine_low', E, 'Engine held at a low steady RPM, in neutral. Set A.', L(ALFA_N, 100.3, 107.3), 4.0, pitched=True)
loop('engine_mid', E, 'Engine held at a middle steady RPM, in neutral. Set A.', L(ALFA_N, 142.0, 150.3), 4.0, pitched=True)
loop('engine_high', E, 'Engine held at the highest steady RPM in the take, in neutral. Set A.', L(ALFA_N, 180.0, 188.8), 4.0, pitched=True)
loop('engine_load_low', E, 'Same car driving at a steady low RPM under load, intake microphone. Set B (load): fuller than set A, layer or swap in while accelerating.', L(ALFA_L, 306.0, 316.0), 4.0, pitched=True)
loop('engine_load_mid', E, 'Driving at a steady middle RPM under load, intake microphone. Set B.', L(ALFA_L, 523.0, 533.0), 4.0, pitched=True)
loop('engine_load_high', E, 'Driving at a steady high RPM under load, intake microphone. Set B.', L(ALFA_L, 642.0, 646.5), 3.5, pitched=True)
loop('engine_exhaust_low', E, 'Flat-six exhaust at a steady low RPM while driving, exhaust microphones. Set C (exhaust): deep, layer under set A or B.', L(P911, 69.0, 80.0), 4.0, xf=0.15, pitched=True)
loop('engine_exhaust_mid', E, 'Flat-six exhaust at a steady middle RPM while driving. Set C.', L(P911, 249.0, 260.0), 4.0, xf=0.15, pitched=True)
loop('engine_exhaust_high', E, 'Flat-six exhaust at the highest steady RPM in the take while driving. Set C.', L(P911, 393.0, 401.5), 4.0, xf=0.15, pitched=True)

# ---------------------------------------------------------------- tyres
T = 'tyre'
loop('tyre_skid_loop', T, 'Powerslide / skid: tyres squealing on tarmac while the car circles. Fade in with slip.', L(SKID4, 104.0, 110.5), 5.0, xf=0.4)
loop('tyre_roll_loop', T, 'Tyre and road roll, wheel-arch microphone at a steady medium speed. Pitch and gain by speed.', L(WHEEL, 12.5, 20.0), 6.0, xf=0.5)
add('tyre_squeal_1', T, 'Short tyre squeal for the start of a powerslide or a hard turn (wet tarmac).', L(SKID3, 0.95, 2.0, fin=0.03, fout=0.12))
add('tyre_squeal_2', T, 'Short tyre squeal, variation.', L(SKID3, 6.45, 7.9, fin=0.03, fout=0.12))
add('tyre_squeal_3', T, 'Short tyre squeal, variation.', L(SKID3, 12.5, 13.75, fin=0.03, fout=0.12))

# ---------------------------------------------------------------- boost
B = 'boost'
loop('boost_loop', B, 'Rocket boost while held: gas burner roar, model jet engine at full blast and a pulse jet underneath.',
     [L(BURNER, 10.0, 15.7, rms=-18), L(RCJET, 55.2, 60.9, rms=-23), L(PULSE, 44.0, 49.7, rms=-25, lp=220)], 4.5, xf=0.5)
add('boost_start', B, 'Boost ignition, played once as the loop starts: a torch whoosh and the burner lighting.',
    [L(TORCH, 0.1, 0.95, peak=-3), L(BURNER, 0.05, 0.9, peak=-8, fout=0.5)])
add('boost_end', B, 'Boost tail, played once on release: the burner shutting off and the jet winding down.',
    [L(BURNER, 24.6, 26.0, peak=-4, fin=0.03, fout=0.2), L(RCJET, 61.6, 62.9, peak=-10, fin=0.05, fout=1.0)])
add('supersonic_boom', B, 'Hit played on reaching top speed: a distant blast with a fighter jet whipping by.',
    [L(BLAST17, 0.0, 2.0, peak=-3, at=0.12, fout=0.6), L(F16, 1.9, 3.7, peak=-7, fin=0.12, fout=0.6)])

# ---------------------------------------------------------------- jump, flip, landing
J = 'jump'
add('jump_1', J, 'Jump: compressed-air shot over a deep thump.', [L(NAIL, 0.04, 0.5, lp=7000, peak=-12, onset=True), L(PASS, 0.0, 0.32, peak=-3, onset=True)])
add('jump_2', J, 'Jump, variation: air release over a deep thump.', [L(AIRREL, 0.0, 0.56, lp=7000, peak=-12, onset=True), L(PUNCH, 0.0, 0.32, peak=-3, onset=True)])
add('jump_3', J, 'Jump, variation: air spurt over a ball thump.', [L(AIRSPURT, 1.32, 1.6, lp=7000, peak=-12, onset=True), L(KB, 1.83, 2.2, peak=-3, onset=True)])
add('flip_whoosh_1', J, 'Double jump / flip whoosh.', L(W_CLOTH, 0.13, 0.62, fin=0.01, fout=0.08))
add('flip_whoosh_2', J, 'Double jump / flip whoosh, variation.', L(W_TEX, 0.04, 0.78, fout=0.08))
add('flip_whoosh_3', J, 'Double jump / flip whoosh, variation (lower).', L(W_ROD, 0.02, 0.62, fout=0.08))
add('flip_whoosh_4', J, 'Double jump / flip whoosh, variation (longer swirl).', L(W_SWIRL, 0.06, 1.0, fout=0.1))
add('land_light_1', J, 'Light landing thud.', L(BF_DIRT, 0.02, 0.62, onset=True, fout=0.1))
add('land_light_2', J, 'Light landing thud, variation (soft).', L(BF_WOOD, 0.0, 0.64, fout=0.1))
add('land_light_3', J, 'Light landing thud, variation (car chassis settling).', L(DROP36, 10.2, 10.75, onset=True, fout=0.15))
add('land_heavy_1', J, 'Heavy landing: a car chassis dropped on the ground.', L(DROP36, 2.94, 4.0, onset=True, fout=0.3))
add('land_heavy_2', J, 'Heavy landing, variation.', L(DROP36, 11.59, 12.6, onset=True, fout=0.3))
add('land_heavy_3', J, 'Heavy landing, variation.', L(DROP36, 23.68, 24.6, onset=True, fout=0.3))

# ---------------------------------------------------------------- ball
BL = 'ball'
add('ball_hit_light_1', BL, 'Car touches the ball lightly: a rubber ball hit.', L(RUBBER, 1.40, 1.86, onset=True, fout=0.1))
add('ball_hit_light_2', BL, 'Light ball touch, variation.', L(RUBBER, 6.71, 7.16, onset=True, fout=0.1))
add('ball_hit_light_3', BL, 'Light ball touch, variation.', L(RUBBER, 33.18, 33.62, onset=True, fout=0.1))
add('ball_hit_light_4', BL, 'Light ball touch, variation.', L(RUBBER, 17.08, 17.62, onset=True, fout=0.1))
CLIPNOTE = 'The loudest hits in this Freesound recording clip (its MP3 peaks pass full scale), so only its quieter hits are used.'
add('ball_hit_medium_1', BL, 'Medium hit on the ball: a large ball bouncing with its ring.', L(BIGBALL, 3.42, 4.08, onset=True, fout=0.12), notes=CLIPNOTE)
add('ball_hit_medium_2', BL, 'Medium ball hit, variation.', L(BIGBALL, 2.70, 3.40, onset=True, fout=0.12), notes='This hit peaks right at full scale in the source: it may be slightly clipped.')
add('ball_hit_medium_3', BL, 'Medium ball hit, variation.', L(BIGBALL, 1.93, 2.66, onset=True, fout=0.12), notes='This hit peaks right at full scale in the source: it may be slightly clipped.')
add('ball_hit_medium_4', BL, 'Medium ball hit, variation (rubber ball).', L(RUBBER, 34.61, 35.05, onset=True, fout=0.1), notes=CLIPNOTE)
add('ball_hit_heavy_1', BL, 'Hard hit on the ball: the large ball played slower and deeper, over an exercise ball thump.',
    [L(BIGBALL, 3.42, 4.08, onset=True, rate=0.72, peak=-3, fout=0.15), L(EXBALL, 3.43, 3.86, onset=True, peak=-5, fout=0.1)])
add('ball_hit_heavy_2', BL, 'Hard ball hit, variation: the large ball slowed, with two ball thumps under it.',
    [L(BIGBALL, 2.70, 3.40, onset=True, rate=0.8, peak=-3, fout=0.15), L(EXBALL, 6.24, 6.70, onset=True, peak=-5, fout=0.1), L(KB, 8.44, 8.9, onset=True, peak=-8, fout=0.1)])
add('ball_hit_heavy_3', BL, 'Hard ball hit, variation: a rubber ball played slower and deeper over two ball thumps.',
    [L(RUBBER, 34.61, 35.05, onset=True, rate=0.7, peak=-3, fout=0.1), L(EXBALL, 7.0, 7.46, onset=True, peak=-6, fout=0.1), L(KB, 3.48, 3.92, onset=True, peak=-6, fout=0.1)])
add('ball_bounce_1', BL, 'Ball bouncing on the pitch: an exercise ball bounce.', L(EXBALL, 1.19, 1.62, onset=True, fout=0.12))
add('ball_bounce_2', BL, 'Ball bounce, variation.', L(EXBALL, 2.70, 3.12, onset=True, fout=0.12))
add('ball_bounce_3', BL, 'Ball bounce, variation.', L(EXBALL, 5.46, 5.92, onset=True, fout=0.12))
add('ball_bounce_4', BL, 'Ball bounce, variation.', L(EXBALL, 9.28, 9.72, onset=True, fout=0.12))
add('ball_wall_1', BL, 'Ball hitting the wall: a basketball on a backboard.', L(BACKBOARD, 0.0, 0.64, fout=0.1))
add('ball_wall_2', BL, 'Ball on wall, variation.', L(BACKBOARD, 2.15, 2.82, onset=True, fout=0.1))
add('ball_wall_3', BL, 'Ball on wall, variation.', L(BACKBOARD, 4.07, 4.74, onset=True, fout=0.1))
add('ball_wall_4', BL, 'Ball on wall, variation.', L(BACKBOARD, 8.01, 8.64, onset=True, fout=0.1))
add('ball_wall_metal_1', BL, 'Ball hitting a metal board (advertising hoarding): for posts, crossbar or metal trim.', L(ADBOARD, 0.0, 0.92, fout=0.15))
add('ball_net_1', BL, 'Ball into the net.', L(NET, 0.02, 0.72, fout=0.15))

# ---------------------------------------------------------------- car collisions
C = 'car'
add('car_bump_1', C, 'Car bumps another car: metal impact.', L(MDROP, 0.0, 0.3, onset=True, fout=0.06))
add('car_bump_2', C, 'Car-to-car bump, variation.', L(MSMASH, 0.78, 1.52, onset=True, fout=0.2))
add('car_bump_3', C, 'Car-to-car bump, variation.', L(MDROP, 3.66, 4.48, onset=True, fout=0.2))
add('car_bump_4', C, 'Car-to-car bump, variation (short, hard).', L(MH004, 0.0, 0.52, fout=0.12))
add('car_wall_1', C, 'Car hits the wall: heavy metal hit with a scrape.', [L(MH199, 0.0, 0.78, peak=-3, fout=0.2), L(SCRAPES, 1.65, 2.6, peak=-10, onset=True, fout=0.3)])
add('car_wall_2', C, 'Car hits the wall, variation.', L(MH090, 0.30, 1.2, onset=True, fout=0.3))
add('car_wall_3', C, 'Car hits the wall, variation.', L(MDROP, 7.40, 8.12, onset=True, fout=0.2))
add('demo_explosion_1', C, 'Demolition: a car blown up. Explosion, crashing metal and glass.',
    [L(GM + 'explosion_large_no_tail_03.wav', 0.0, 1.0, peak=-3, fout=0.25), L(DESIGN44, 0.68, 2.3, peak=-9, onset=True, fout=0.6), L(GLASS, 0.44, 2.3, peak=-13, onset=True, at=0.08, fout=0.8)])
add('demo_explosion_2', C, 'Demolition, variation.',
    [L(GM + 'explosion_med_long_tail_01.wav', 0.0, 2.0, peak=-3, fout=0.5), L(MSMASH, 3.83, 5.3, peak=-10, onset=True, at=0.05, fout=0.5), L(BOTTLE, 0.0, 1.3, peak=-14, at=0.1, fout=0.5)])

# ---------------------------------------------------------------- goal
G = 'goal'
CRACK = [L(FIREWORK, 0.0, 3.2, peak=-5, fout=1.0), L(MORTAR, 0.25, 0.98, peak=-7, onset=True, fout=0.2)]
BODY = [L(GM + 'explosion_large_08.wav', 0.0, 3.3, peak=-3, fout=0.8), L(EXP8, 0.0, 5.2, peak=-7, fout=2.5)]
SUB = [L(SUBHIT, 0.0, 1.25, peak=-6, fout=0.3), L(BLAST26, 0.0, 2.7, peak=-8, lp=160, fout=0.8)]
add('goal_explosion', G, 'Goal explosion, all three layers mixed: crack, body and sub.', CRACK + BODY + SUB, ch=2, fout=0.5)
add('goal_explosion_crack', G, 'Goal explosion, crack layer alone (firework burst and a mortar): to mix your own.', CRACK, ch=2)
add('goal_explosion_body', G, 'Goal explosion, body layer alone (two large explosions).', BODY, ch=2)
add('goal_explosion_crackle', G, 'Goal explosion, crackle tail alone: the firework burst highpassed to its sparkle, ~4 s decaying (the long bright crackle after the blast).', L(FIREWORK, 0.25, 4.4, hp=2500, peak=-3, fin=0.02, fout=3.4), ch=2)
add('goal_explosion_sub', G, 'Goal explosion, sub layer alone (low hit and a distant blast, low-passed).', SUB, ch=2)
add('goal_horn_long', G, 'Stadium goal horn: a long truck horn blast.', L(TRUCKHORN, 15.3, 19.0, onset=True, fout=0.35))
add('goal_horn_airhorn', G, 'Stadium goal horn, variation: an air horn with its natural decay.', L(HORN_LONG, 6.3, 11.7, fin=0.012, fout=0.3), notes='The source is a very hot recording (its MP3 peaks pass full scale), so the sustained part is probably clipped; the decay is clean. Use goal_horn_long or goal_horn_short if it sounds harsh.')
add('goal_horn_short', G, 'Stadium goal horn, short: an industrial multi-tone air horn.', L(HORN_IND, 0.3, 2.35, onset=True, fout=0.12))
add('goal_siren', G, 'Hand-cranked siren winding up and down: goal celebration or alarm.', L(SIREN, 0.2, 8.8, fout=1.5))
add('crowd_goal_roar_1', G, 'Crowd roar on a goal: a big stadium surge.', L(SHOW1 + 'Crowd Cheering Exterior, Big Surge*.wav', 0.4, 10.6, fin=0.1, fout=1.5), ch=2)
add('crowd_goal_roar_2', G, 'Crowd roar on a goal, variation: an arena crowd as a team scores.', L(BBALL + 'Score 4*.wav', 1.8, 10.3, fin=0.15, fout=1.5), ch=2)
add('crowd_goal_roar_3', G, 'Crowd roar on a goal, variation: a short arena swell.', L(SHOW2 + 'Crowd Cheering Interior, Female Crowd, Short Swell 24*.wav', 0.05, 4.4, fin=0.05, fout=0.6), ch=2)

# ---------------------------------------------------------------- crowd
CR = 'crowd'
loop('crowd_ambience_loop', CR, 'Stadium ambience: a football crowd chanting. The bed under a match.', L(SB + 'SBssa_Crowd Chanting 019.wav', 0.5, 23.5), 20.33, xf=2.0, ch=2, notes='Loop length is five rounds of the chant (one round measured at 4.07 s) so the rhythm carries across the join.')
loop('crowd_murmur_loop', CR, 'Quiet stadium crowd, talking: a calmer bed for kickoff, replays or menus.', L(SB + 'SBssa_Crowd Talking 010.wav', 61.0, 82.0), 18.0, xf=2.0, ch=2)
add('crowd_ooh_1', CR, 'Near miss: a football crowd reacting to a missed goal.', L(SB + 'SBssa_Goal Miss 002.wav', 0.3, 6.5, fin=0.1, fout=2.0), ch=2)
add('crowd_ooh_2', CR, 'Near miss, variation: an arena crowd on a lost chance.', L(BBALL + 'Lost Opportunities 3*.wav', 3.3, 7.3, fin=0.1, fout=1.2), ch=2)
add('crowd_boo_1', CR, 'Crowd booing: for an own goal or a demolition.', L(SB + 'SBssa_Crowd Booing 002.wav', 2.8, 9.5, fin=0.3, fout=1.5), ch=2)
add('crowd_cheer_1', CR, 'Cheer: for a save, a big hit or a win.', L(CHEERS13, 0.1, 4.6, fin=0.03, fout=0.5), ch=2)
add('crowd_cheer_2', CR, 'Cheer, variation: a short stadium swell.', L(SHOW1 + 'Crowd Cheering Interior Short Swell 2*.wav', 0.0, 6.2, fin=0.05, fout=1.0), ch=2)
add('crowd_cheer_3', CR, 'Cheer, variation: a small crowd cheering and clapping.', L(GAF, 0.0, 8.0, fin=0.05, fout=1.5), ch=2)

# ---------------------------------------------------------------- boost pads
P = 'pad'
add('pad_small_1', P, 'Small boost pad pickup: a torch whoosh played faster and brighter.', L(TORCH, 0.1, 0.95, rate=1.6, fout=0.06))
add('pad_small_2', P, 'Small boost pad pickup, variation: a short electronic whoosh (designed sound, not a field recording).', L(EBEEP, 0.50, 0.96, fin=0.015, fout=0.08), real=False)
add('pad_big_1', P, 'Big boost pad pickup: a full whoosh with an electric surge (designed sounds).',
    [L(W_MORPH, 0.09, 1.7, peak=-3, fout=0.2), L(SURGE, 0.0, 1.45, peak=-9, fout=0.3)], real=False)
add('pad_big_2', P, 'Big boost pad pickup, variation: an energy blast with a torch whoosh (the blast is a designed sound).',
    [L(PACC, 1.85, 3.36, peak=-3, fin=0.02, fout=0.3), L(TORCH, 0.1, 0.95, peak=-6)], real=False)

# ---------------------------------------------------------------- UI and referee
U = 'ui'
add('countdown_beep', U, 'Countdown 3, 2, 1: one beep, 440 Hz. Play it three times (electronic beep).', L(BEEPS, 4.69, 5.32, onset=True, fout=0.05), real=False)
add('countdown_go', U, 'Countdown "go": the same beep an octave up, 880 Hz (electronic beep).', L(BEEPS, 0.08, 0.6, onset=True, fout=0.05), real=False)
add('ui_click', U, 'Menu click: a real light switch.', L(SWITCH, 0.0, 0.12, fout=0.02))
add('ui_hover', U, 'Menu hover / scroll tick (designed UI sound).', L(KPOW + 'UI_SoundPack11_Scroll_v09.wav', 0.47, 0.70, onset=True, fout=0.03), real=False)
add('ui_select', U, 'Menu confirm (designed UI sound).', L(KPOW + 'UI_SoundPack8_Select_v2.wav', 0.47, 0.74, onset=True, fout=0.03), real=False)
add('ui_back', U, 'Menu back (designed UI sound).', L(KPOW + 'UI_SoundPack11_Back_v1.wav', 0.48, 0.76, onset=True, fout=0.03), real=False)
add('whistle_long', U, 'Referee whistle, one long note: kickoff.', L(SAMBA, 2.78, 4.26, onset=True, fout=0.05))
add('whistle_short', U, 'Referee whistle, short: a restart after a goal.', L(SAMBA, 0.12, 0.66, onset=True, fout=0.08))
add('whistle_final', U, 'Referee whistle, the longest note: full time.', L(SAMBA, 11.22, 13.42, onset=True, fout=0.05))
add('match_end_horn', U, 'Final buzzer stand-in: one boat horn blast at full time.', L(BOATHORN, 0.0, 2.75, onset=True, fout=0.1))
add('overtime_horn', U, 'Overtime sting: a hand-held air horn blast.', L(HORN_CAN, 0.44, 3.75, onset=True, fout=0.15))
add('buzzer_electronic', U, 'Short electronic buzzer beep (not an arena buzzer; see GAPS.md).', L(BUZZ, 0.0, 0.62, fout=0.04), real=False)
