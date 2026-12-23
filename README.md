# Soulslop, Oswald
- [Play it](https://rowdaboat.github.io/soulslop-oswald).
- Model: Claude Opus 5.6 Max, Ultracode (Stopped after 18 hs, told it to wrap up)
- Prompt:
  ```
  Let's create a soulslike game, the game consists of fighting a single boss in a dungeon scenario.
  
  # Camera
  The camera is third person, it has two modes:
  - Orbit Mode (default):
    - [Horizontal Mouse Move] or [Right Stick] moves rotates the camera around the character.
    - [Vertical Mouse Move] or [Right Stick] moves pitch the camera.
    - [Shift] or [Right Stick Click] targets a near enemy in view, going to Target Mode
    - this camera only rotates around the character when the user presses the inputs
  - Target Mode:
    - the camera stays in a straight line between the character and the focused target, behind the character at a fixed distance.
    - the target has a glowing marker.
    - [Middle Click], or [Right Stick] switches targets.
    - switching targets must reaccomodate the cameara smoothly
    - pressing shift or clicking the right stick goes back to Orbit Mode.
  
  # Controls
  - [Right Click] or [R1] executes a light attack with the right hand weapon, consuming some stamina.
  - [Shift+Right Click] or [R2] executes a heavy attack with the right hand weapon, consuming more stamina.
  - [Holding Left Click] or [Holding L1] raises the shield, consuming stamina gradually.
  - [Shift+Left Click] tries to parry an attack.
  - [WASD] and [Left Stick] moves the character depending on the camera mode:
      - in orbit mode, it moves towards the direction of the stick relative to the camera.
      - in target mode, the character walks backwards, sideways or forward depending on the movement direction and the y-flattened forward vector between the target and the character.
  - [1] or [DPad Up]: uses a potion.
  
  # Character
  The character is a medieval knight in a dark metal full armor, a helmet, and a ragged red cape, equiped with a sword and shield.
  The sword gleams and swings leaving a ghostly very light blue trail. The sword's glow lights things around it dimly.
  The character has health and stamina. 
  The character ccan drink up to 5 potions to heal himself, drinking a potion restores 50% of health.
  Stamina is spent with each attack, and recovers all the time, slow enough to make the player choose when to attack and when to disengage carefuly.
  
  # Combat rules
  Attacking is commitment:
    - once an attack has started, the character cannot cancel it until the attack is finishing.
    - when an attack is finishing, the attack can be chained with a follow up.
  Blocking and parrying:
    - blocking an attack negates 75% of its damage, the attack follows through.
    - parrying an attack negates 100% of its damage, sparks shoot from the impact and the attack sequence is interrupted.
    - failing a parry negates 25% of the attack's damage.
  
  # Boss
  The boss is named 'Oswald, Gilded Dark Knight'. He is twice as tall as the player, he's a dark knight with huge black mace that gleams with a golden aura, and leaves golden magic glows where it strikes.
  He wears a black metal full armor with spikes, the helmet features long vertical slits for visibility, through which two glowing red eyes can be seen.
  The boss's attack sequences are:
  Mace light:
    - raise the mace with one hand, looking towards the player, announcing the attack
    - strike down, locked in a direction, wait a quarter of a second
    - move a step to the player, dragging the mace
    - strike up, locked in a direction
    - strike in a big circle hitting everything around him
    - each attack deals 100% damage
  Mace heavy:
    - raise the mace with two hands, announcing the attack
    - strike down causing 200% damage to anything hit by the mace
    - the strike generates a golden shockwave that hits for 75% damage
  Golden Circlet:
    - The boss conjures and shoots three golden circlets with one hand one after the other
    - The circlets leave a trail
    - The circlets follow the player
    - The circlets can be parried for 100% damage negation, or blocked for 75% damage negation.
  When he's not attacking, the boss is following the player, applying pressure.
  The attacks he makes are chosen part randomly part based on distance.
  The boss's life is enough to resist 21 hits by the player.
  The boss's player's life is enough to resist 8 100% damage hits.
  
  # UI
  - The boss's health bar is big, appears centered at the bottom of the screen, with the boss's name on top of it.
  - The player's health and stamina bars is top right, stamina below health.
  - The potions show as a potion icon with a "x5" label next to it, on the lower left corner.
  
  # Environment
  The environment is an old dungeon with stone walls with shackles, jails, torches that provide enough illumination, skeletons and cracked skulls.
  The area is big enough to hold both the boss and the player, but not enough to allow the player to disengage permanentyl.
  
  # Music and SFx
  - Ominous music, as any good old souls game.
  - Add SFx for hitting, blocking, parrying, potions, etc.
  
  # Flow
  The player enters the dungeon, the player gains control, and the battle starts playing ominous music and showing the bosses life bar with his name, and it finishes with either a "Boss Vanquished" notice, or a "Defeated in Battle" screen, after that the game prompts to press a button to retry.
  
  # Artistic/Graphical Style
  Include two graphic styles with mostly the same assets, and make them hot-swappable:
  - Human proportions should be kept realistic.
  - Souls-like style: realisitc dark fantasy, room with dark corners, wear and tear, bloom for magic spells, weapon's gleam, and details, metallic armor and weapon reflections and specular lighting with performant techniques.
  - Retro-arcade style: saturated and colorful, pixelated, low res textures, magic spells, weapons's gleam, and details built with alpha blended sprites.
  - Both styles should be hot-swappable with a single keypress [F1] or [Start], metallic armor lighting with cheap retro tricks.
  
  # Tech Stack
  This game is browser based.
  Use js/ts+three.js with the WebGPU renderer.
  
  # Final Notes
  Visual fidelity is a primary acceptance criterion. I want a polished, visually convincing dark fantasy game, with the presentation quality of a modern indie Soulslike.
  - Use detailed 3D mesh characters with realistic anatomical proportions.
  - Do not construct characters from visible geometric primitives such as spheres, cylinders or boxes.
  - Use actual skeletal animation with bone hierarchies, skinned meshes, animation clips, crossfading and animation state machines.
  - Use Blender or other available 3D authoring tools to create and export original GLTF/GLB assets.
  - You may source appropriately licensed external models, animations, PBR materials and environmental assets. Prefer high-quality existing assets over simplistic procedural approximations.
  - Armor must feature believable overlapping plates, articulated joints, leather straps, chainmail, fabric, surface imperfections and ornamental details.
  - Build a cohesive Gothic dungeon with architectural depth, vaulted ceilings, irregular stonework, environmental debris and atmospheric lighting.
  - Implement physically based materials with albedo, normal, roughness and metallic maps where appropriate.
  - Implement dynamic shadows, ambient occlusion, cinematic color grading, volumetric lighting or convincing approximations, bloom and atmospheric particles.
  - Animation quality must communicate momentum, weight, anticipation and impact.
  - Prioritize visual quality over implementation speed.
  - Do not settle for placeholder graphics or a technical demonstration.
  - Inspect screenshots throughout development and critically evaluate them against the requested visual standard. Iterate until the result is convincing.
  - Work autonomously through multiple internal implementation and refinement passes without waiting for my feedback.
  - You may use parallel agents to independently develop the character assets, environment, animation system and gameplay systems.
  - Make assumptions, when in doubt imitate what's standard for Soulslike games.
  ```
