title: Multiplayer and client-side prediction
short: Multiplayer: fixed ticks, savable state, send inputs not results, no sound or saving in the rules, test with lag. Cheetah (PurrNet) only for fast shared worlds, pin its version; not for single player or turn-based. Hidden information needs a dedicated server.

CHOOSE FIRST. Single player: no netcode; keep rules and drawing apart, fixed ticks, inputs in a queue. Turn-based, cards: plain messages. Fighting, sports, small co-op action, shared physics: rollback of the whole match. Ranked shooter or hidden information: dedicated server, predict own player, rewind shots. Very many players: server decides, others interpolated.
HOW. Apply own input at once, keep unconfirmed inputs; on the server's answer restore the confirmed state and replay them.
RULES. 1 Fixed ticks, no clock or frame time. 2 All state that changes the outcome is savable, random state too. 3 No sound, particles or saving in the rules: ticks run again. 4 Send what the player wants, never the result. 5 Guess by repeating held input, never jump or fire. 6 Don't predict what can't be undone. 7 Resend unconfirmed inputs. 8 Smooth only the picture. 9 Fixed order in lists, same build for all. 10 Run each tick twice and compare. 11 Test as a guest with delay, jitter, loss.
CHEETAH (PurrNet, MIT, free, new since Dec 25, 2026: pin the version and tell the user). Every machine runs the same match, only inputs are sent. Must players agree on it? Yes: match (position, health, score). No: this machine (camera, UI, sound). Own physics, slightly different feel.
CHEETAH IN PRACTICE. Data sent grows with players, not objects. After a wrong guess the whole match replays several ticks in one frame, so keep a tick cheap and measure it. Input that misses its tick is left out; pick a room region near all players. Spawns are predicted too. A forbidden call (engine clock) gives an error with the line before the game starts. Bugs: Time Travel window (pause, go back, save a recording, replay it) and the Desync Check (names the field that differs). Animation only for show: view; when a hit depends on it: PurrAnimator in the match.
NOT CHEETAH: single player, turn-based. Own C or C++ engine: GGPO is the known choice.
TELL THE USER: default Consensus rooms use PurrNet's online relay; a released game then needs a free PurrNet project and sends the match's compiled code there. They can't hide information or rewind shots. Independent: player hosted, own network, own server. A hosting player can cheat; aimbots aren't stopped.
Docs: https://purrnet.dev/docs/cheetah https://github.com/pond3r/ggpo https://gabrielgambetta.com/client-side-prediction-server-reconciliation.html

[[unity]]
Unity 2022.3+. Class derives from SimulatedIdentity; [Simulate] each tick, [Command] from the UI, [View] or View(() => ...) for show. Match.deltaTime, not Time.deltaTime. PurrRigidbody, not Rigidbody. Input gives the owner's input; Instantiate is predicted. Random.Range is allowed. [On<...>] reacts to events of the match. Tick rate: on the PurrRunner, 60 by default (with a PurrNet NetworkManager: on that, 20), not Fixed Timestep. Tools > PurrNet Cheetah > Time Travel. Right-click a script, Make Simulated. Anonymous usage data is on by default, in finished games too: Project Settings > PurrNet Cheetah > Privacy.

[[godot]]
Godot 4.5+. Script extends SimulatedIdentity or a simulated body. #@simulate above a function runs it each tick, #@command @with_ownership for UI requests. Names starting with _ stay local; _process only shows. Simulated.view(func(): ...) for sounds. Settings: Project Settings > Cheetah. Sends no usage data.

[[unreal]]
Unreal 5.8, early, names may change. ASimulatedActor, UPROPERTY fields are the match's, SIMULATE() each tick, COMMAND(WithOwnership), Match::Spawn instead of SpawnActor, Purr Body instead of Simulate Physics. Tick and BeginPlay only show. Missing: World Partition streaming, split screen, ACharacter, 2D physics, mobile and console builds. Sends no usage data.

[[web]]
Three.js, React Three Fiber, Babylon.js, Phaser, PixiJS with TypeScript and Vite. Class extends Simulated; @simulate, @command, @view, @local. Match.deltaTime. Make objects with Name.spawn(), not new. Released pages need the project's public key for Consensus rooms. Sends no usage data.
