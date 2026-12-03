"""Word lists the busy-photographer seed builds its plans from.

This module holds data only. `busy_photographer_builder` picks from these lists
with a seeded random generator, so every plan gets its own client, brief, setups,
shots and notes instead of a copy of one of the 30 sample plans. The lists are
written so that a picked shot title reads like something a photographer would
type ("Wide frame: the couple walking on the old stone steps").
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Framing:
    """One way to frame a shot, with the advice that goes in its description.

    Attributes:
        shot_type: A value the `planner.shot.shot_type` column allows.
        title_stem: The start of the shot title, such as "Wide frame".
        advice: One sentence of how-to that starts the shot description.
    """

    shot_type: str
    title_stem: str
    advice: str


@dataclass(frozen=True)
class ShootTheme:
    """Everything the seed needs to invent one kind of shoot.

    Attributes:
        subject: The `subject` value stored on the shoot schedule.
        has_client: True when the shoot is for a paying client with a name. A
            personal project (street, architecture, cityscape) has none.
        is_studio_style: True when the day starts with a lighting setup block.
        plan_name_templates: Plan names. `{client}` and `{place}` are replaced.
        request_templates: The sentence the photographer typed to the session.
            `{client}`, `{place}` and `{mood}` are replaced.
        goal_sentences: The first paragraph of the plan description.
            `{client}`, `{place}` and `{mood}` are replaced.
        setup_names: Names for groups of shots that share one camera position.
        location_names: Names for the places inside one venue.
        framings: The shot types this kind of shoot uses.
        shot_subjects: What is in front of the camera.
        shot_settings: Where in the venue it happens, as a "on/by/against" phrase.
        poses: Direction given to the subject.
        roles: Roles a contact can have on this kind of shoot.
    """

    subject: str
    has_client: bool
    is_studio_style: bool
    plan_name_templates: tuple[str, ...]
    request_templates: tuple[str, ...]
    goal_sentences: tuple[str, ...]
    setup_names: tuple[str, ...]
    location_names: tuple[str, ...]
    framings: tuple[Framing, ...]
    shot_subjects: tuple[str, ...]
    shot_settings: tuple[str, ...]
    poses: tuple[str, ...]
    roles: tuple[str, ...]


SHOOT_THEMES: tuple[ShootTheme, ...] = (
    ShootTheme(
        subject="engagement",
        has_client=True,
        is_studio_style=False,
        plan_name_templates=(
            "{client} engagement session",
            "{client}: engagement at {place}",
            "{client} couple's portraits, {place}",
            "Proposal follow-up shoot for {client}",
        ),
        request_templates=(
            "Plan an {mood} engagement session for {client} at {place}.",
            "{client} just got engaged. They want {mood} couple's photos around {place}.",
            "Book an engagement shoot at {place} for {client}, {mood} feel, no stiff poses.",
        ),
        goal_sentences=(
            "{client} want relaxed, {mood} photos of the two of them at {place}, with a few frames they can print large.",
            "The couple chose {place} because it is where they met. Keep the pictures quiet and close.",
            "These pictures go on the save-the-date cards for {client}, so leave room in some frames for text.",
        ),
        setup_names=("Walking together", "Close and quiet", "Laughing and moving", "The ring", "Golden-light portraits", "Wide and scenic"),
        location_names=("Riverside path", "Old stone steps", "Garden gate", "Corner cafe", "Overlook", "Tree-lined lane"),
        framings=(
            Framing("wide", "Wide frame", "Keep both people small in the frame so the place is part of the story."),
            Framing("medium", "Waist-up", "Shoot over one shoulder and wait for the real smile after the joke."),
            Framing("full_length", "Full-length", "Step back far enough to keep feet in the frame and the horizon level."),
            Framing("close_up", "Close-up", "Fill the frame with faces and hold focus on the nearest eye."),
            Framing("detail", "Detail", "Look for hands, the ring, or a sleeve. Use a longer lens and a wide aperture."),
            Framing("establishing", "Scene-setter", "Show the whole spot first so the client remembers where this was."),
        ),
        shot_subjects=("the couple walking", "the couple laughing", "a forehead-to-forehead moment", "her hand holding his", "the couple dancing slowly", "him lifting her", "the couple facing away", "the ring catching the light"),
        shot_settings=("on the old stone steps", "by the water", "under the trees", "against a brick wall", "in a doorway", "on a quiet street", "beside a parked bicycle", "at a cafe window", "on the grass", "along the railing"),
        poses=("Walk slowly toward the camera and look at each other, not at the lens.", "Stand close, forehead to forehead, eyes closed.", "One person whispers something funny to the other.", "Hold hands and swing arms while walking.", "Lean on the wall, shoulder to shoulder, look out of frame.", "Slow dance, no counting steps."),
        roles=("Client", "Partner", "Maid of honor", "Best man", "Family member", "Second shooter"),
    ),
    ShootTheme(
        subject="portrait",
        has_client=True,
        is_studio_style=True,
        plan_name_templates=(
            "{client} headshots",
            "{client}: team portraits at {place}",
            "Founder portraits for {client}",
            "{client} personal-brand session",
        ),
        request_templates=(
            "Set up {mood} headshots for {client} around {place}.",
            "{client} needs new portraits for a website. {mood} and approachable. Use {place}.",
            "Book a portrait day for {client} at {place}, {mood} look.",
        ),
        goal_sentences=(
            "{client} need a set of {mood} portraits for the website, LinkedIn, and a press kit, shot at {place}.",
            "A short, efficient session for {client}: two backgrounds, three outfits, and a clean set of crops.",
            "{client} dislike being photographed, so the plan keeps setups simple and the pace calm.",
        ),
        setup_names=("Clean backdrop", "Window light", "Seated and relaxed", "Action and movement", "Environmental", "Final crops"),
        location_names=("Studio corner", "Window wall", "Lobby", "Rooftop", "Stairwell", "Loading dock"),
        framings=(
            Framing("close_up", "Headshot", "Focus on the eye nearest the lens and keep the chin slightly forward."),
            Framing("medium", "Chest-up", "Leave a little space above the head for flexible cropping."),
            Framing("medium", "Seated", "Turn the chair about 30 degrees from the camera and lean the person in."),
            Framing("full_length", "Full-length", "Shoot from hip height so the legs look natural and the frame stays calm."),
            Framing("wide", "Environmental", "Show the workplace behind the person but keep it soft."),
            Framing("detail", "Detail", "Hands, a notebook, or a tool. Gives the editor a cutaway."),
        ),
        shot_subjects=("the client smiling", "a serious look to camera", "a laugh mid-sentence", "arms crossed and relaxed", "a candid look away", "the client at a desk", "walking toward camera", "leaning on a doorway"),
        shot_settings=("against a plain wall", "by a large window", "on a stool", "in the lobby", "on the stairs", "at the desk", "near a plant wall", "in open shade outside"),
        poses=("Shoulders at an angle, chin down a little, then up.", "Think of something you are proud of, then relax your face.", "Hands in pockets, weight on the back foot.", "Look just past the lens, then snap back to it.", "Sit forward with elbows on knees.", "Laugh at the assistant's joke."),
        roles=("Client", "Marketing lead", "Assistant", "Makeup artist", "Art director", "Office manager"),
    ),
    ShootTheme(
        subject="fashion",
        has_client=True,
        is_studio_style=True,
        plan_name_templates=(
            "{client} lookbook",
            "{client}: campaign day at {place}",
            "{client} seasonal collection shoot",
            "Capsule drop for {client}",
        ),
        request_templates=(
            "Plan a {mood} lookbook for {client} at {place}.",
            "{client} launches a collection soon. Shoot it {mood}, mostly full-length. Location: {place}.",
            "Set up a campaign day for {client} at {place} with a {mood} mood.",
        ),
        goal_sentences=(
            "A lookbook for {client}, {mood} in tone, with every outfit shot full-length, mid-length and in detail at {place}.",
            "{client} need hero images for the launch plus a set of clean product-first frames for the shop.",
            "Fast change times matter on this one. Group shots by outfit so the model changes once per setup.",
        ),
        setup_names=("Look one", "Look two", "Look three", "Hero frames", "Accessories", "Movement and wind", "Detail pass"),
        location_names=("Main set", "Alley", "Concrete wall", "Courtyard", "Stairs", "Rooftop edge"),
        framings=(
            Framing("full_length", "Full-length", "Keep the whole outfit in the frame with a little air at the feet."),
            Framing("medium", "Mid-length", "Crop at the hip to show the cut and fabric."),
            Framing("close_up", "Beauty", "Tight on the face. Check hair and makeup before every frame."),
            Framing("detail", "Fabric detail", "Move in on stitching, buttons, or texture with side light."),
            Framing("wide", "Wide set", "Let the model be small in the frame and use the architecture."),
            Framing("establishing", "Opening frame", "The first image of the series. Sets the tone for the others."),
        ),
        shot_subjects=("the model in the first outfit", "the coat in motion", "a turn with the skirt flaring", "the model seated low", "a back view of the jacket", "the accessories on a ledge", "a hand on the collar", "the model leaning on a car"),
        shot_settings=("against the concrete wall", "on the stairs", "in the courtyard", "in front of a graffiti door", "at the end of the alley", "on the rooftop edge", "under a bridge", "beside a tall window"),
        poses=("Walk through the frame and look back over the shoulder.", "Hands in the coat pockets, chin lifted.", "Turn slowly so the fabric swings.", "Sit on the ground, one knee up.", "Stand still, then drop the shoulders on the beat.", "Look into the distance, not at the lens."),
        roles=("Client", "Model", "Makeup artist", "Hair stylist", "Wardrobe stylist", "Art director", "Assistant"),
    ),
    ShootTheme(
        subject="editorial",
        has_client=True,
        is_studio_style=False,
        plan_name_templates=(
            "{client} magazine feature",
            "Editorial for {client} at {place}",
            "{client}: story shoot, {place}",
            "Cover test for {client}",
        ),
        request_templates=(
            "Plan an editorial shoot for {client} at {place}. {mood}, with a cover option.",
            "{client} want a story-driven set at {place}, {mood} and a little tense.",
            "Set up a magazine shoot for {client} using {place}, {mood} look.",
        ),
        goal_sentences=(
            "A six-page feature for {client} shot at {place}, {mood} in tone, with one frame planned as the cover.",
            "{client} want a story, not a catalogue: one subject, one place, and a clear beginning and end.",
            "The editor asked for vertical and horizontal versions of every key frame at {place}.",
        ),
        setup_names=("Opening spread", "The conversation", "Quiet interlude", "Cover options", "Portraits for the pull-quote", "Closing image"),
        location_names=("Main room", "Back stairs", "Entrance", "Terrace", "Kitchen", "Street corner"),
        framings=(
            Framing("wide", "Spread opener", "Leave a quiet area of the frame for the headline."),
            Framing("medium", "Interview frame", "Natural light, and let the subject talk while you shoot."),
            Framing("close_up", "Pull-quote portrait", "Tight and honest. One frame that works as a full page."),
            Framing("full_length", "Full figure", "Use the architecture to frame the subject, and hold still."),
            Framing("detail", "Object detail", "A hand, a book, a cup. Something that says who this person is."),
            Framing("establishing", "Context frame", "Show the place the story happens in."),
        ),
        shot_subjects=("the subject at work", "a pause between answers", "the subject on the phone", "a long look out of the window", "the subject in the doorway", "hands around a coffee cup", "a walk down the corridor", "the subject among the props"),
        shot_settings=("by the window", "at the kitchen table", "in the entrance hall", "on the back stairs", "on the terrace", "at the street corner", "next to a bookcase", "in a low chair"),
        poses=("Keep talking and ignore the camera.", "Sit sideways in the chair and look at the door.", "Lean on the frame and fold your arms slowly.", "Stand in the light and wait for it to move.", "Walk slowly and stop when you feel like it.", "Read a page, then look up."),
        roles=("Client", "Editor", "Subject", "Stylist", "Photo assistant", "Writer"),
    ),
    ShootTheme(
        subject="lifestyle",
        has_client=True,
        is_studio_style=False,
        plan_name_templates=(
            "{client} family afternoon",
            "{client}: family portraits at {place}",
            "{client} three-generation photos",
            "Holiday-card shoot for {client}",
        ),
        request_templates=(
            "Plan a {mood} family session for {client} at {place}.",
            "{client} want family photos with the kids and grandparents at {place}, {mood}.",
            "Book a lifestyle shoot for {client} around {place}, {mood} feel.",
        ),
        goal_sentences=(
            "A family session for {client} at {place}: one formal group frame, then mostly candid, {mood} pictures.",
            "{client} have young kids, so the plan keeps setups short and leaves time for snack breaks.",
            "{client} want pictures for the holiday card, so one frame needs room for text.",
        ),
        setup_names=("Everyone together", "The kids", "Grandparents", "Walking and talking", "Playing", "Parents and one child"),
        location_names=("Lawn", "Playground", "Front steps", "Garden bench", "Path", "Picnic spot"),
        framings=(
            Framing("wide", "Group frame", "Get on a step stool so the back row is not hidden. Take several in a row."),
            Framing("medium", "Candid", "Stay back with a longer lens and let the family forget you."),
            Framing("full_length", "Walking", "Shoot from the front and keep the kids in focus."),
            Framing("close_up", "Kid portrait", "Get down on one knee, then wait for the kid to look up."),
            Framing("detail", "Little things", "Small hands, shoes, a toy. Keep it quick."),
            Framing("establishing", "Arrival", "A wide frame of the group walking in. Good for an album opener."),
        ),
        shot_subjects=("the whole family", "the kids running", "grandparents with the youngest", "a parent carrying a child", "siblings holding hands", "the family on a blanket", "a quiet moment with the baby", "everyone laughing at the dog"),
        shot_settings=("on the front steps", "on the lawn", "by the playground", "on the garden bench", "along the path", "under the big tree", "on a picnic blanket", "in the open shade"),
        poses=("Everyone hug the person in the middle.", "Parents swing the kids on three.", "Walk toward me, and talk about dinner.", "Tickle the smallest one.", "Sit close and look at the baby, not at me.", "Race to the tree, then turn around."),
        roles=("Client", "Parent", "Grandparent", "Child", "Family friend", "Second shooter"),
    ),
    ShootTheme(
        subject="product",
        has_client=True,
        is_studio_style=True,
        plan_name_templates=(
            "{client} product day",
            "{client}: catalogue shots at {place}",
            "{client} launch images",
            "Packshots and lifestyle for {client}",
        ),
        request_templates=(
            "Plan a product shoot for {client} at {place}, {mood}, clean white plus lifestyle frames.",
            "{client} have a new range. Shoot packshots and styled scenes, {mood}, at {place}.",
            "Set up product photography for {client} using {place} for the lifestyle scenes.",
        ),
        goal_sentences=(
            "Catalogue and launch images for {client}: clean packshots first, then {mood} lifestyle scenes at {place}.",
            "{client} will crop to square, 4:5 and 16:9, so every hero frame keeps margin on all sides.",
            "Colour accuracy matters: shoot a grey card at the start of each setup for {client}.",
        ),
        setup_names=("White sweep packshots", "Hero angles", "Scale and context", "Styled scenes", "Texture and detail", "Hands and use"),
        location_names=("Sweep table", "Window table", "Kitchen set", "Bench", "Outdoor table", "Shelf wall"),
        framings=(
            Framing("medium", "Hero angle", "Three-quarter view with a soft shadow and a clean edge."),
            Framing("wide", "Lifestyle scene", "Place the product among props that tell the use story."),
            Framing("detail", "Texture", "Side light at a low angle to show the material."),
            Framing("close_up", "Label and logo", "Straight on, with no reflections across the type."),
            Framing("full_length", "Full range", "All items lined up with equal spacing."),
            Framing("establishing", "Scale shot", "Put a hand or familiar object in the frame to show size."),
        ),
        shot_subjects=("the bottle", "the full range lined up", "the pouch open", "a hand holding the product", "the box and the product", "the product on a stone slab", "a pour in mid-air", "the product in a shopping tote"),
        shot_settings=("on the white sweep", "on a marble tile", "on a wooden board", "by the window", "on a linen cloth", "against a coloured paper", "beside fresh herbs", "on a metal tray"),
        poses=("Rotate the product a quarter turn between frames.", "Hand enters from the right, holds still, leaves.", "Keep the label facing camera at all times.", "Add one prop at a time and shoot between each.", "Mist the surface lightly and shoot fast.", "Wipe fingerprints before each frame."),
        roles=("Client", "Brand manager", "Stylist", "Assistant", "Retoucher", "Art director"),
    ),
    ShootTheme(
        subject="architecture",
        has_client=False,
        is_studio_style=False,
        plan_name_templates=(
            "{place} lines and light",
            "{place} geometry study",
            "{place} in the afternoon",
            "{place}: facades and shadows",
            "Concrete and glass near {place}",
        ),
        request_templates=(
            "Plan a {mood} architecture walk around {place} focused on lines and shadows.",
            "I want to photograph {place} with long lenses and {mood} light. Plan it.",
            "Architecture study at {place}, {mood}, mostly wide and abstract.",
        ),
        goal_sentences=(
            "A personal study of {place}: repeating patterns, strong shadows, and {mood} light on the facade.",
            "Shoot {place} with a tilt-shift lens and bracket the sky. Keep verticals straight.",
            "Look for the one angle at {place} that nobody else photographs, then shoot it three ways.",
        ),
        setup_names=("Approach and context", "Facade patterns", "Interior geometry", "Stairs and voids", "Details and materials", "Skyline views"),
        location_names=("Main entrance", "Plaza", "Atrium", "Side street", "Stairwell", "Roof terrace"),
        framings=(
            Framing("wide", "Wide facade", "Keep the verticals straight and shoot from across the street."),
            Framing("establishing", "Context shot", "Include the street and sky so the building has a place."),
            Framing("detail", "Material detail", "Look for joints, rivets, or worn stone and fill the frame with them."),
            Framing("medium", "Pattern crop", "Crop tight on a repeating pattern and cut out the sky."),
            Framing("full_length", "Vertical lines", "Stand low and shoot up to exaggerate the height."),
            Framing("close_up", "Shadow edge", "Wait for the shadow line to hit a corner, then shoot."),
        ),
        shot_subjects=("the main facade", "a window grid", "a spiral staircase", "the shadow of a balcony", "a concrete wall texture", "the entrance canopy", "reflections in the glass", "a bridge between buildings"),
        shot_settings=("from across the street", "from the plaza", "from the stair landing", "at the corner", "from below", "through the atrium", "on the roof terrace", "at the loading bay"),
        poses=("No people. Wait for a clear frame.", "Include one distant person for scale.", "Wait for a passer-by to step into the light.", "Shoot a clean frame, then one with a person.", "Handheld at 1/250s or faster.", "Tripod and a two-second timer."),
        roles=("Building manager", "Guide", "Second shooter", "Friend", "Security contact", "Assistant"),
    ),
    ShootTheme(
        subject="street",
        has_client=False,
        is_studio_style=False,
        plan_name_templates=(
            "{place} street walk",
            "{place} faces and doorways",
            "{place}: people in light",
            "Market morning at {place}",
            "{place} after the rain",
        ),
        request_templates=(
            "Plan a {mood} street walk around {place}, people and doorways.",
            "I want a morning of street photography at {place}, {mood}, small camera only.",
            "Street shoot at {place}. {mood}, candid, nothing staged.",
        ),
        goal_sentences=(
            "A walk through {place} looking for people in good light, {mood} in tone, with no staged pictures.",
            "Work one block of {place} slowly and shoot only when the light and the person line up.",
            "A quiet personal project at {place}: layers, reflections, and small gestures.",
        ),
        setup_names=("Wide street views", "People in the frame", "Layers and framing", "Light and shadow", "Reflections", "Small gestures"),
        location_names=("Main street", "Market", "Side lane", "Crossing", "Square", "Waterfront"),
        framings=(
            Framing("wide", "Street view", "Include leading lines and let people enter the frame."),
            Framing("full_length", "Passer-by", "Pick a bright wall and wait for someone to walk through."),
            Framing("medium", "Shopkeeper", "Ask first, smile, and stay a minute."),
            Framing("close_up", "Face in light", "Expose for the highlights and let the shadows go."),
            Framing("detail", "Small thing", "A hand on a rail, a bicycle bell, a stack of crates."),
            Framing("establishing", "Opening frame", "The scene as you first see it, before you walk in."),
        ),
        shot_subjects=("a person crossing the street", "a vendor arranging fruit", "a cyclist passing", "two friends talking", "a child at a window", "a dog waiting by a door", "a reflection in a shop glass", "a hand raising a shutter"),
        shot_settings=("at the market entrance", "in a patch of light", "under an awning", "at the crossing", "against a coloured wall", "through a window", "at the corner", "along the waterfront"),
        poses=("Candid. No direction.", "Ask first, then shoot without talking.", "Wait for the light, not the person.", "Follow the movement with a slower shutter.", "Shoot from the hip and check the frame later.", "Stay in one spot for ten minutes."),
        roles=("Walking partner", "Local guide", "Assistant", "Friend", "Shop owner", "Second shooter"),
    ),
    ShootTheme(
        subject="cityscape",
        has_client=False,
        is_studio_style=False,
        plan_name_templates=(
            "{place} skyline",
            "{place} at blue hour",
            "{place} rooftops and reflections",
            "{place}: the city from above",
            "Long exposures at {place}",
        ),
        request_templates=(
            "Plan a {mood} skyline shoot at {place}, tripod and long exposures.",
            "I need a cityscape plan for {place}, {mood}, with a sunset and blue hour sequence.",
            "Shoot the city from {place}. {mood}, wide, and sharp to the corners.",
        ),
        goal_sentences=(
            "A sunset-to-dark sequence at {place}, {mood} in tone, with a tripod, a remote release, and bracketed exposures.",
            "Capture {place} in three light conditions: late sun, blue hour, and full dark with lights on.",
            "Pick one viewpoint at {place} and shoot it through the changing light every ten minutes.",
        ),
        setup_names=("Late sun", "Blue hour wide", "Long exposures", "Details and windows", "Night lights", "Reflections"),
        location_names=("Viewpoint", "Bridge", "Rooftop", "Pier", "Hill", "Waterfront"),
        framings=(
            Framing("wide", "Skyline", "Level the horizon, bracket three stops, and use a two-second timer."),
            Framing("establishing", "Opening view", "The whole scene in the last good light."),
            Framing("medium", "Mid-distance", "Pick one tower and frame it with foreground lines."),
            Framing("detail", "Window pattern", "A long lens on a lit grid of windows."),
            Framing("full_length", "Vertical tower", "Shoot portrait orientation and keep the top in the frame."),
            Framing("close_up", "Light trails", "Slow shutter on moving traffic, ten to thirty seconds."),
        ),
        shot_subjects=("the skyline", "the tallest tower", "a bridge with traffic", "the harbour lights", "the reflections in the water", "a row of lit windows", "the sunset over the roofs", "the empty plaza"),
        shot_settings=("from the viewpoint", "from the bridge", "from the rooftop", "from the pier", "from the hill", "from the waterfront", "across the water", "from the car park roof"),
        poses=("No people. Tripod and remote release.", "Bracket three exposures, two stops apart.", "ISO 100, f/8, bulb for the trails.", "Wait for the last light on the tower.", "Focus once at the hyperfocal distance, then do not touch.", "Check the horizon after every frame."),
        roles=("Assistant", "Friend", "Venue contact", "Second shooter", "Security contact", "Driver"),
    ),
)

SHARED_MOODS = ("relaxed", "bright", "moody", "warm", "clean", "dramatic", "playful", "quiet", "elegant", "natural", "cinematic", "soft")

SHARED_LIGHTINGS = (
    "Open shade with a white reflector on the left.",
    "Window light from camera right, no fill.",
    "Low sun behind the subject with a gold reflector.",
    "Softbox at 45 degrees and a small fill card.",
    "Overcast sky. Expose for the face, keep the sky bright.",
    "Hard midday sun. Move the subject into a doorway.",
    "Blue-hour ambient plus one off-camera flash on a stand.",
    "Practical lights in the scene, boosted by a small LED panel.",
    "Backlit with a bounce card in front for a soft face.",
    "Side light through a gap in the wall.",
    "Dusk light only. Raise ISO and keep the shutter above 1/160.",
    "Large diffused source overhead, with a reflector below the chin.",
)

SHARED_SHOT_TIPS = (
    "Take a safety frame first, then try something riskier.",
    "Shoot vertical and horizontal.",
    "Check the background for poles and bright spots before each frame.",
    "Check focus on the screen after the first three frames.",
    "Take five frames in a burst and pick the best later.",
    "Ask for one more pose before moving on.",
    "Keep the strap off the subject's shoulder.",
    "Leave room on the right in case the client wants to add text.",
    "Take one frame without the flash for comparison.",
    "If the light changes, come back to this one at the end.",
)

SHARED_LOGISTICS_SENTENCES = (
    "Park on the street near {place} and allow 15 minutes to walk in with the gear.",
    "Meet at {place} 30 minutes before the start so the light can be checked.",
    "There is a small cafe near {place} that opens early, so the crew can warm up there.",
    "Bring a small step stool and a reflector. Carry the rest in one bag to move quickly.",
    "If it rains, move under the nearest covered area and keep the long lens in the bag.",
    "Check the sun position at {place} the day before and adjust the order of setups.",
    "Phone the venue the day before. They sometimes close a section without notice.",
    "Charge all four batteries the night before and format the cards at the start.",
    "{place} gets crowded after 10:00, so do the wide frames first.",
    "Pack water and a snack. There is no shop close to {place}.",
    "Print two copies of the shot list. The phone battery drains quickly in the cold.",
    "Take a short test frame at {place} to check white balance before the main set.",
)

SHARED_CLIENT_REQUEST_SENTENCES = (
    "The client asked for at least one frame with natural laughter.",
    "The client does not want any frame with sunglasses.",
    "The client wants every key frame in both colour and black and white.",
    "The client will bring a small dog and wants it in two frames.",
    "The client asked for a final gallery within ten days.",
    "The client prefers the left side of their face, so shoot from camera right.",
    "The client has a hard stop and must leave on time.",
    "The client wants the first ten edited images the same evening.",
    "The client asked that no faces appear in the background.",
    "The client wants to review the shot list the day before.",
)

SHARED_POST_SHOOT_SENTENCES = (
    "The light changed faster than expected, so the third setup was shot twice.",
    "The client loved the second setup and asked for a bigger print of it.",
    "Ran about fifteen minutes late because of traffic. Cut one setup short.",
    "The reflector helped a lot in the open shade. Bring it next time.",
    "The venue asked us to stay off the stairs, so the stairs setup was skipped.",
    "A passer-by walked into two frames. Check those before delivering.",
    "Battery died halfway through the last setup. Bring a fifth battery.",
    "The long lens was the right choice for the candid frames.",
    "The client asked for more close-ups, so we added six to the end.",
    "Raw files are backed up to two drives. Delivery gallery due in a week.",
)

SHARED_NOTE_TITLES = (
    "Client brief",
    "Parking and access",
    "Must-have frames",
    "Gear checklist",
    "Backup plan if it rains",
    "Contact numbers",
    "Delivery notes",
    "Edit style references",
)

SHARED_FAILURE_REASONS = (
    "The assistant could not find a place that matched the request.",
    "The date was in the past and the person did not give a new one.",
    "The city could not be found by the place search.",
    "The assistant stopped after too many unanswered questions.",
)

SHARED_ACTIVITY_TITLES = {
    "arrive": ("Arrive and scout", "Arrive and walk the site", "Load in and check the light", "Meet the client"),
    "lighting_setup": ("Build the lighting", "Set up lights and test", "Light the set", "Set the backdrop and test frames"),
    "travel": ("Move to the next spot", "Walk to the next location", "Drive to the next location", "Relocate gear"),
    "break": ("Break", "Water and snack break", "Quick break", "Lunch"),
    "packup": ("Pack up", "Pack up and back up cards", "Wrap and backup", "Pack the gear"),
}

SHARED_PARTICIPANT_NOTES = (
    "Prefers morning shoots.",
    "Allergic to lilies. Avoid them in the styling.",
    "Always late by ten minutes. Add a buffer.",
    "Likes to see the camera screen between setups.",
    "Brings a full kit and works fast.",
    "Prefers to be called, not texted.",
    "Needs two weeks' notice for any new date.",
    "Wants prints, not just a gallery.",
    "Good with kids and animals.",
    "Best contacted by email in the evening.",
)

PARTICIPANT_FIRST_NAMES = (
    "Amara", "Ben", "Chiara", "Dmitri", "Elena", "Farid", "Grace", "Hiro", "Imani", "Jonas",
    "Katya", "Liam", "Mina", "Noor", "Oscar", "Priyanka", "Quentin", "Rosa", "Sven", "Tariq",
    "Uma", "Viktor", "Wen", "Ximena", "Yusuf", "Zara", "Aaron", "Bianca", "Callum", "Dalia",
    "Emeka", "Freya", "Gabriel", "Hana", "Ivan", "Josephine", "Kwame", "Lucia", "Mateo", "Nadia",
    "Olu", "Paloma", "Rafael", "Sanaa", "Tomas", "Ursula", "Vera", "Walid", "Yara", "Zeke",
)

PARTICIPANT_LAST_NAMES = (
    "Abara", "Bergstrom", "Castellano", "Dubois", "Eriksen", "Fofana", "Gallagher", "Haddad", "Ibarra", "Jovanovic",
    "Kimura", "Lindgren", "Mbeki", "Nakamura", "Ortega", "Petrov", "Quinn", "Rahimi", "Sandoval", "Tanaka",
    "Underhill", "Vasquez", "Whitaker", "Xu", "Yilmaz", "Zielinski", "Adeyemi", "Brandt", "Cortez", "Dlamini",
    "Esposito", "Fernandes", "Gupta", "Holloway", "Ivanova", "Jensen", "Kowalski", "Laurent", "Moreau", "Nwosu",
    "Okonkwo", "Pereira", "Rossi", "Silva", "Thompson", "Uchida", "Verma", "Wagner", "Yamada", "Zhang",
)

NAME_QUALIFIERS = ("second visit", "revisit", "wet-weather version", "with the 35mm", "early start", "late start", "extended cut", "short version")

MOODBOARD_FOLDER_NAMES = (
    "Colour palette", "Poses", "Lighting", "Locations", "Wardrobe", "Composition", "Details",
    "Client favourites", "Edit style", "Backgrounds", "Props", "Hair and makeup",
)

MOODBOARD_CAPTIONS = (
    "Soft side light like this, no fill.",
    "The client pointed at this one first.",
    "Love the negative space on the left.",
    "Warm tones, but keep the skin natural.",
    "Low angle, wide lens.",
    "This crop for the opening frame.",
    "Colour grade to match this.",
    "Same mood, but less contrast.",
    "Candid, not posed.",
    "Shadow shapes on the wall.",
    "Layered foreground and background.",
    "Strong leading lines.",
    "Muted palette with one bright accent.",
    "Backlit, with a little flare.",
    "Symmetry works best here.",
    "",
    "",
    "",
)

MOODBOARD_TAGS = (
    "warm", "cool", "moody", "bright", "pastel", "high contrast", "film", "golden hour", "blue hour",
    "backlit", "shadows", "minimal", "texture", "colour pop", "monochrome", "wide", "close", "candid",
    "symmetry", "leading lines", "portrait", "street", "client pick", "grade",
)

# Each palette is a few RGB colours that look good together. A board draws its pictures from two of them, so the
# board looks like one mood and not random noise.
MOODBOARD_PALETTES = (
    ((255, 183, 94), (214, 92, 61), (92, 38, 48), (255, 232, 196)),
    ((26, 74, 92), (232, 140, 72), (240, 214, 170), (12, 28, 40)),
    ((30, 40, 82), (92, 76, 140), (214, 150, 170), (12, 14, 32)),
    ((250, 218, 221), (203, 228, 222), (255, 245, 214), (186, 196, 232)),
    ((34, 70, 52), (122, 150, 84), (216, 206, 150), (18, 32, 26)),
    ((255, 52, 120), (40, 220, 230), (24, 16, 56), (250, 230, 60)),
    ((235, 235, 235), (150, 150, 150), (70, 70, 70), (16, 16, 16)),
    ((160, 112, 76), (214, 180, 140), (92, 64, 44), (244, 230, 210)),
)
