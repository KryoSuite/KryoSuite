title: Making a 3D film or animation
short: 3D film by code in Blender: own new file, never the user's open scene. Plan the shots, build one part at a time, render single pictures and look at them, fix, then the full film. Feet that touch the ground must not slide.

PLAN. Length, format, look, then each shot: what is seen, what moves, where the camera is. Prove the hardest moment first, at final quality, before building the rest.
BUILD. Blender without a window, started with --factory-startup, always in an own new file in the project folder. KryoSuite's Blender tools do this by themselves: give each job its own scene name. Never delete or change what the user has open. One part per task, about 400 lines at most: shape, material, movement, light, camera.
LOOK. After each part render a small picture from two sides and look at it. Floating parts, holes, wrong size and dull light don't show in number checks. Let a second check, not the builder's own test, look for faults in odd cases.
WALKING. When a foot lands, lock it to the ground until it pushes off. Body leans forward a little, arms swing opposite to the legs, head stays steady. Check every frame: a loaded foot that moves is a fault.
LIGHT. A main light, a softer second one, one from behind. Round off sharp edges a little. Real sizes in metres. Surfaces need small uneven spots, else they look like plastic.
TIME. Rough version small and quick. Then stills at final quality. Only then the whole film, picture by picture, so a stop loses nothing.
STUCK. After about an hour on one idea, take another way.
FILES TO LEARN FROM (MIT): https://github.com/remi-kailli/blender-procedural-animation-skill https://github.com/aminghaseminia/blender-animation-skill
Bloodshot (https://github.com/anomalyco/bloodshot) writes films in its own language. On Windows still experimental: only when the user asks for it.
