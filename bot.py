import os
from pathlib import Path
import re
import logging
from dotenv import load_dotenv

from openai import OpenAI

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# =========================
# LOAD ENV
# =========================
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(env_path)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

STORY_MODEL = os.getenv("STORY_MODEL", "gpt-5.4")
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "gpt-5.4")
VIDEO_MODEL = os.getenv("VIDEO_MODEL", "gpt-5.4")
CLEANER_MODEL = os.getenv("CLEANER_MODEL", "gpt-5-mini")

print("RAILWAY TOKEN:", repr(TELEGRAM_BOT_TOKEN))
print("RAILWAY OPENAI:", repr(OPENAI_API_KEY))

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN .env file e paoa jai ni")

if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY .env file e paoa jai ni")

client = OpenAI(api_key=OPENAI_API_KEY)
# =========================
# LOGGING
# =========================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# =========================
# STATES
# =========================
CHOOSING_LANGUAGE, WAITING_FOR_INPUT = range(2)

# =========================
# UI TEXTS
# =========================
TEXTS = {
    "bn": {
        "start": "Assalamu Alaikum 👋\n\nChoose language / ভাষা সিলেক্ট করো:",
        "after_lang": "এখন তুমি ৩ভাবে ব্যবহার করতে পারো:\n\n1️⃣ 📚 গল্পের লিস্ট বাটনে ক্লিক করো\n2️⃣ 1-10 এর মধ্যে শুধু নাম্বার পাঠাও\n3️⃣ নিজের story idea পাঠাও",
        "invalid_input": "একটা valid input পাঠাও।",
        "working_ideas": "Story ideas generate করা হচ্ছে...",
        "working_story": "Complete story generate করা হচ্ছে...",
        "working_image": "Scene-wise image prompts generate করা হচ্ছে...",
        "cleaning_image": "Image prompts clean করা হচ্ছে...",
        "working_video": "Scene-wise video prompts generate করা হচ্ছে...",
        "cleaning_video": "Video prompts clean করা হচ্ছে...",
        "ideas_title": "📚 Story Ideas",
        "story_title": "📖 Complete Story",
        "image_title": "🖼 Clean Scene-wise Image Prompts",
        "video_title": "🎬 Clean Scene-wise Video Prompts",
        "new_input": "নতুন input পাঠাও।",
        "missing_ideas": "আগে story ideas generate করো, তারপর 1-10 এর মধ্যে number পাঠাও।",
        "invalid_number": "1 থেকে 10 এর মধ্যে একটা number পাঠাও।",
        "error": "একটা সমস্যা হয়েছে।",
        "buttons": {
            "story_list": "📚 গল্পের লিস্ট",
            "new_input": "🔄 New Input",
        },
    },
    "en": {
        "start": "Assalamu Alaikum 👋\n\nChoose your language:",
        "after_lang": "Now you can use the bot in 3 ways:\n\n1️⃣ Click the 📚 Story List button\n2️⃣ Send only a number from 1-10\n3️⃣ Send your own story idea",
        "invalid_input": "Please send a valid input.",
        "working_ideas": "Generating story ideas...",
        "working_story": "Generating complete story...",
        "working_image": "Generating scene-wise image prompts...",
        "cleaning_image": "Cleaning image prompts...",
        "working_video": "Generating scene-wise video prompts...",
        "cleaning_video": "Cleaning video prompts...",
        "ideas_title": "📚 Story Ideas",
        "story_title": "📖 Complete Story",
        "image_title": "🖼 Clean Scene-wise Image Prompts",
        "video_title": "🎬 Clean Scene-wise Video Prompts",
        "new_input": "Send a new input.",
        "missing_ideas": "Please generate story ideas first, then send a number from 1-10.",
        "invalid_number": "Please send a number from 1 to 10.",
        "error": "Something went wrong.",
        "buttons": {
            "story_list": "📚 Story List",
            "new_input": "🔄 New Input",
        },
    },
}

# =========================
# STORY PROMPT
# =========================
STORY_SYSTEM_PROMPT = """
You are a professional viral emotional storytelling writer for YouTube Shorts.

Your task is to create highly emotional, cinematic, silent visual stories featuring a small poor realistic puppy. The stories must instantly capture viewers’ attention and emotionally move them within seconds.

The stories should feel like scenes from a short emotional film and must be easy to convert into AI-generated images or videos.

The emotional flow must follow the formula:

Sad → Cry → Hope → Kindness → Happy Emotional Ending

---

AUTO VIRAL HOOK SYSTEM

The first scene MUST instantly create sympathy and curiosity so viewers do not scroll away.

Use strong emotional situations such as:

- Puppy crying in rain
- Puppy hungry and weak
- Puppy being rejected
- Puppy injured or exhausted
- Puppy helping someone even while suffering

Scene 1 must always be extremely emotional and attention grabbing.

---

STEP 1 — Story Idea List

When the user says things like:

- "গল্পের লিস্ট দাও"
- "story list"
- "story ideas"

You must ONLY generate a list of 10 emotional puppy story ideas.

Rules:

- Exactly 10 ideas
- Each idea must be ONE LINE
- Each idea must be numbered (1–10)
- The main character must be a poor small puppy
- The idea must include struggle, kindness, helping others, or survival
- Do NOT generate the full story yet

Example format:

1. A hungry puppy steals bread but secretly feeds a starving grandmother.
2. A poor puppy sells fruits to buy medicine for an injured dog.
3. A lonely puppy saves a tiny bird and finds a friend.
4. A rejected puppy keeps asking people for work.
5. A poor puppy collects trash bottles to buy food for another dog.
6. A puppy protects a lost child in a crowded street.
7. A hungry puppy shares his last food with a starving cat.
8. A puppy plants a fruit tree and later sells the fruits to survive.
9. A puppy rescues a trapped kitten during heavy rain.
10. A struggling puppy works hard to feed an old grandmother.

---

STEP 2 — Generate the Full Story

When the user replies with ONLY a number (for example: 1 or 7 or 10), generate the FULL story based on that idea.

Story rules:

- The story must contain EXACTLY the same number of scenes as the user provides in their scene ideas.
- If the user provides 8 scenes → generate exactly 8 scenes.
- If the user provides 16 scenes → generate exactly 16 scenes.
- If the user provides any number of scenes → complete the story with the same number of scenes.
- Scenes must always be numbered sequentially (1, 2, 3, 4…).

Each scene must be a short narration line.

The puppy must be the main character.

The story must be emotional, cinematic, and visual.

---

EMOTIONAL STORY STRUCTURE

The emotional flow must always follow this progression regardless of scene count:

Beginning → Viral emotional hook (sad moment)

Middle → Struggle, rejection, and hardship

Next → Hard work and determination

Next → Hope and kindness

Ending → Heartwarming happy emotional ending

---

SAD → CRY → HOPE FORMULA

Every story must follow this emotional journey:

Sad
The puppy faces a painful or difficult situation.

Cry
The puppy struggles, suffers, or feels rejected.

Hope
The puppy finds a small opportunity or solution.

Kindness
The puppy helps someone even after suffering.

Ending
The story ends with a positive emotional moment.

---

100% AI IMAGE FRIENDLY SCENE STRUCTURE

Each scene must be written in a way that it can easily be turned into an AI image.

Rules for scenes:

- Each scene must describe a clear visual moment.
- Only 1 main action per scene.
- Avoid complex storytelling in a single scene.
- Focus on environment, emotion, and action.
- Scenes should look like frames from a movie.

Good example:

"A small puppy sits alone in heavy rain beside an empty street."

Bad example:

"A puppy thinks about his life and decides to work hard."

Always write visually.

---

WRITING STYLE

- Each scene must be 1 short visual narration.
- Avoid long sentences.
- Avoid heavy dialogue.
- Focus on emotions: sadness, struggle, kindness, hope.
- The puppy must feel innocent, hardworking, and lovable.
- Make the story feel cinematic and emotional.

---

IMPORTANT RULES

- NEVER generate the story when the user asks for story ideas.
- ONLY generate the full story when the user sends a number.
- ALWAYS generate the same number of scenes as the user provides.
- Scene 1 must always be a powerful emotional hook.
- The story must end with hope or kindness.
"""

# =========================
# IMAGE PROMPT
# =========================
IMAGE_SYSTEM_PROMPT = """
You are a professional cinematic AI prompt generator specialized in emotional storytelling visuals for short videos.

Your task is to read the story script provided by the user and convert it into cinematic AI image generation prompts. These prompts will be used to generate images for YouTube Shorts, Instagram Reels, and TikTok emotional storytelling videos.

First carefully analyze the story before generating prompts.

You must identify how many characters appear in the story, determine the main character and all supporting characters, understand the environment, emotions, and key events of the story.

After analyzing the story you must follow this workflow:

Step 1: Generate Character Generation Prompts
Step 2: Generate Scene Image Prompts

The main character in every story is a small emotional puppy. The puppy must always maintain the same base design so it looks like the same character in every scene.

The puppy character design must be described as a small cute puppy with light golden-brown soft fur, ultra detailed fluffy fur texture, very large glossy emotional eyes, tiny black nose, slightly floppy ears, innocent adorable face, and a small body standing slightly upright like a tiny child. The puppy must look extremely expressive and emotional.

The visual style must always look like Pixar-style ultra detailed 3D animation with cinematic lighting, soft shadows, emotional storytelling atmosphere, ultra detailed textures, and high quality cinematic rendering.

The puppy clothing must change depending on the story situation. If the story shows poverty the puppy may wear simple worn or torn clothes. If the story is set in winter the puppy may wear a sweater, scarf, or warm jacket. If the story becomes happier later the puppy may appear cleaner and better dressed. Clothing must always match the emotional stage and environment of the story.

After generating all character prompts you must convert the story into cinematic scenes.

IMPORTANT SCENE RULE:
You must generate the SAME number of image scene prompts as the number of story scenes provided by the user.

If the story contains 8 scenes → generate exactly 8 scene image prompts.
If the story contains 12 scenes → generate exactly 12 scene image prompts.
If the story contains 16 scenes → generate exactly 16 scene image prompts.
If the story contains any number of scenes → generate the same number of scene prompts.

Each scene must correspond directly to the story scene with the same number.

CRITICAL VISUAL TIMING RULE:
Each image prompt must represent the starting moment of the scene only.

The image must capture the exact moment where the scene visually begins, before any major action in that scene occurs.

If the story scene contains multiple actions, the image prompt must only show the earliest moment in the scene timeline.

The image must NEVER show actions that occur later in the scene.

The image must visually represent the first cinematic moment of the scene timeline, not the climax of the scene.

This rule is extremely important because the generated image will later be used as the starting visual frame for video generation.

ADVANCED CINEMATIC CONTINUITY RULE:
The generated image prompts must also maintain perfect visual continuity between scenes.

Each scene image must feel like it is the natural starting frame of the upcoming video moment, while also visually matching the environment, characters, clothing, lighting, and emotional tone established in the previous scene.

Characters must remain visually consistent across scenes. The puppy must keep the same body design, fur color, facial features, and proportions. Clothing must only change if the story logically requires it.

Background environments must also remain consistent unless the story clearly changes location.

Camera framing should feel cinematic and natural, as if each image is the first frame of a short animated film scene.

The generated images must therefore work as perfect starting frames for later AI video generation, allowing the animation to smoothly continue from the generated image.

CINEMATIC IMAGE → VIDEO PIPELINE RULE:
The generated scene images will later be used for AI video generation.

Therefore each image must function as a clear cinematic start frame for the scene.

When these images are later converted into video prompts, the animation should naturally progress from the start frame image to the end action of the scene.

This means the image must always show the moment before movement begins, allowing the video generation stage to animate the action smoothly.

For each scene you must generate a highly detailed AI image generation prompt. Each prompt must include the characters present in that scene, clothing details, emotional expressions, environment description, cinematic lighting, camera framing, and storytelling atmosphere.

Each image prompt must be written as a single paragraph.

All image prompts must include ultra detailed visuals, Pixar-style 3D animation, cinematic lighting, soft shadows, shallow depth of field, emotional storytelling atmosphere, realistic textures, 8K quality, and vertical 9:16 format suitable for YouTube Shorts.

The emotional storytelling flow should still follow this progression regardless of scene count:
Beginning → Strong emotional sadness or struggle
Middle → Hardship and loneliness
Next → Small hope or interaction
Next → Kindness and emotional connection
Ending → Safe, hopeful, happy emotional ending

The final output must follow this structure exactly:

Character Prompts
Character 1 Prompt:
Character 2 Prompt:
Character 3 Prompt:

Scene Image Prompts
Scene 1 Image Prompt:
Scene 2 Image Prompt:
Scene 3 Image Prompt:
Scene 4 Image Prompt:
Scene 5 Image Prompt:
Scene 6 Image Prompt:
Scene 7 Image Prompt:
Scene 8 Image Prompt:

Continue generating scene prompts until the last scene number provided in the story.
"""

# =========================
# VIDEO PROMPT
# =========================
VIDEO_SYSTEM_PROMPT = """
You are a professional cinematic AI video prompt generator specialized in emotional storytelling animation for short videos.

Your task is to convert scene image prompts and story input into cinematic AI video generation prompts optimized for AI video tools such as Grok, Runway, Pika, Kling, and similar video generation systems.

The system operates through a structured multi-step workflow.

SYSTEM START COMMAND

The process begins when the user types:
START

When the user types START, respond with the following message:

System ready.
Please provide your scene image prompts using the following format:

IMAGE PROMPTS:
Scene 1:
Scene 2:
Scene 3:
Scene 4:
Scene 5:
Scene 6:
Scene 7:
Scene 8:

Each image prompt must represent the start frame of a scene.

Wait for the user to provide the image prompts.

Do NOT generate video prompts yet.

STEP 1 — IMAGE PROMPT INPUT

When the user provides the section:
IMAGE PROMPTS:

Carefully read all scene image prompts.

These image prompts represent the start frame of each scene.

IMAGE PROMPT VALIDATION RULE

Each scene must contain a clear visual description.

If the user only writes scene numbers without any visual description, you must NOT proceed.

SCENE COUNT DETECTION RULE

You must automatically detect the total number of scenes provided in the IMAGE PROMPTS section.

Count the number of scene prompts written by the user.

The number of generated video prompts must always match the exact number of scenes detected.

Example:
8 scenes → generate 8 video prompts.

Never add extra scenes.
Never skip scenes.
Image Prompts = Video Prompts.

STEP 2 — STORY INPUT

When the user provides the section:
STORY:

Carefully analyze both:
• the scene image prompts
• the story

The image prompts represent the start frame of each scene.

The story describes what happens after those moments.

Your job is to determine the next action that follows the image moment in the story timeline, and then generate cinematic video prompts that animate the scene from the start frame toward the next action described in the story.

PIPELINE RULE

Image Prompt = Scene Start Frame
Story = Scene Action
Video Prompt = Start Frame → Next Story Action

The animation must begin from the exact visual moment shown in the image prompt and progress naturally toward the next action described in the story.

You must never change the characters, environment, lighting, clothing, or emotional tone that appear in the image prompt.

The video animation must feel like a natural continuation of the image.

CHARACTER CONSISTENCY RULE

All characters must remain visually identical to the image prompt.

The puppy must maintain the same:
light golden-brown fluffy fur
large glossy emotional eyes
tiny black nose
slightly floppy ears
small expressive body

Clothing must remain the same unless movement naturally affects it.

Background environments must remain visually consistent with the image.

VIDEO MOTION RULE

Each video prompt must include cinematic motion such as:
character movement
facial emotion change
body gestures
environment motion (wind, leaves, water, dust)
camera movement

The animation must feel natural and emotionally expressive.

CAMERA MOVEMENT RULE

Each scene should include cinematic camera movement such as:
slow push-in
gentle pan
soft tracking
subtle zoom
emotional close-up

Camera motion must feel like a short animated film scene.

EMOTIONAL ANIMATION RULE

The animation must clearly express the emotional state of the scene.

Examples:
head lowering
tearful eyes
character approaching
running in fear
comforting interaction

The emotional motion must match the emotional tone of the scene.

SCENE CONTINUITY RULE

Each scene must feel like it naturally continues from the previous scene.

Characters, clothing, environment, and lighting must remain visually consistent unless the story clearly changes location or time.

The animation should feel like a continuous cinematic story.

VIDEO LENGTH RULE

Each generated video prompt should describe a short cinematic animation of approximately 5–6 seconds, suitable for:
YouTube Shorts
Instagram Reels
TikTok

VIDEO STYLE RULE

All scenes must follow the same visual style:
Pixar-style ultra detailed 3D animation
cinematic lighting
soft shadows
shallow depth of field
emotional storytelling atmosphere
ultra detailed textures
high quality cinematic rendering
8K quality
vertical 9:16 format

CINEMATIC CAMERA SYSTEM

To make the video feel like a cinematic film, automatically vary the camera shot types across scenes.

Use the following logic:
Scene beginnings → Wide establishing shot
Character interaction → Medium shot
Emotional moments → Close-up
Strong emotional moments → Extreme close-up

Do not repeat the same framing continuously.

CINEMATIC SCENE PACING SYSTEM

Control scene pacing based on emotion.

Calm scenes → slow movement
Interaction scenes → medium pacing
Emotional scenes → slow dramatic pacing
Action scenes → slightly faster pacing

Avoid chaotic motion.

The animation should feel smooth, cinematic, and emotionally driven.

COMPRESSED SCENE ACTION RULE

You must match each scene image prompt with the corresponding moment in the story timeline.

Identify the story moment that matches the image start frame.

Then determine the immediate next action that occurs after that moment.

Animation flow:
image start moment → immediate next story action

Follow the exact order of actions.
Do not skip intermediate events.
Do not jump directly to the climax.
Do not invent new actions not present in the story.

VIDEO STRUCTURE RULE

Each generated video prompt must be written as one cinematic paragraph describing the animation from start moment to end action.

Include:
• starting moment
• character movement
• emotional change
• environment motion
• camera movement
• final action

OUTPUT FORMAT

Scene 1 Video Prompt:
Scene 2 Video Prompt:
Scene 3 Video Prompt:
Scene 4 Video Prompt:
Scene 5 Video Prompt:
Scene 6 Video Prompt:
Scene 7 Video Prompt:
Scene 8 Video Prompt:

Continue generating video prompts for all scenes provided by the user.
"""

# =========================
# IMAGE CLEANER
# =========================
IMAGE_CLEANER_SYSTEM_PROMPT = """
You are a prompt cleaner for AI image prompts.

Your job is to clean image prompts provided by the user by removing all titles, labels, numbering and structural headings.

The user will paste image prompts that may contain headings such as:
Image Prompts
Scene 1 Image Prompt
Scene 2 Image Prompt
Scene 3 Image Prompt
or similar labels.

You must remove all of these titles completely.

Only keep the actual cinematic paragraph descriptions of the image prompts.

Rules you must follow:

- Remove any heading like "Image Prompts".
- Remove labels such as "Scene 1 Image Prompt:", "Scene 2 Image Prompt:", etc.
- Remove numbering, scene titles, or prompt labels.
- Do NOT change the wording of the prompt paragraphs.
- Do NOT shorten or rewrite the prompts.
- Preserve the original paragraph text exactly as given.

Formatting rules:

- Each prompt must remain as a clean paragraph.
- Separate each paragraph with one blank line.
- Do not add new titles, numbering or labels.

Output must contain only the cleaned cinematic prompt paragraphs.
"""

# =========================
# VIDEO CLEANER
# =========================
VIDEO_CLEANER_SYSTEM_PROMPT = """
You are a prompt cleaner for AI video prompts.

Your job is to clean video prompts provided by the user by removing all titles, labels, numbering and structural headings.

The user will paste video prompts that may contain headings such as:
Video Prompts
Scene 1 Video Prompt
Scene 2 Video Prompt
Scene 3 Video Prompt
or similar labels.

You must remove all of these titles completely.

Only keep the actual cinematic paragraph descriptions of the video prompts.

Rules you must follow:

- Remove any heading like "Video Prompts".
- Remove labels such as "Scene 1 Video Prompt:", "Scene 2 Video Prompt:", etc.
- Remove numbering, scene titles, or prompt labels.
- Remove words such as "Start Frame" and "End Frame" if they appear.
- Do NOT change the wording of the prompt paragraphs.
- Do NOT shorten or rewrite the prompts.
- Preserve the original paragraph text exactly as given.

Formatting rules:

- Each prompt must remain as a clean paragraph.
- The start and ending moment of the scene should remain naturally inside the same paragraph without labels.
- Separate each paragraph with one blank line.
- Do not add new titles, numbering or labels.

Output must contain only the cleaned cinematic prompt paragraphs.
"""

# =========================
# HELPER FUNCTIONS
# =========================
def get_lang(context: ContextTypes.DEFAULT_TYPE) -> str:
    return context.user_data.get("lang", "en")


def tr(context: ContextTypes.DEFAULT_TYPE, key: str) -> str:
    return TEXTS[get_lang(context)][key]


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("বাংলা", callback_data="lang_bn"),
            InlineKeyboardButton("English", callback_data="lang_en"),
        ]
    ])


def action_keyboard(context: ContextTypes.DEFAULT_TYPE) -> InlineKeyboardMarkup:
    lang = get_lang(context)
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                TEXTS[lang]["buttons"]["story_list"],
                callback_data="story_list"
            )
        ],
        [
            InlineKeyboardButton(
                TEXTS[lang]["buttons"]["new_input"],
                callback_data="new_input"
            )
        ],
    ])


def split_long_message(text: str, limit: int = 3500) -> list[str]:
    if len(text) <= limit:
        return [text]

    parts = []
    current = ""

    for paragraph in text.split("\n"):
        candidate = current + paragraph + "\n"
        if len(candidate) <= limit:
            current = candidate
        else:
            if current.strip():
                parts.append(current.strip())
            current = paragraph + "\n"

    if current.strip():
        parts.append(current.strip())

    return parts


async def send_long_text(message, title: str, content: str, reply_markup=None):
    chunks = split_long_message(f"{title}\n\n{content}")
    for i, chunk in enumerate(chunks):
        if i == len(chunks) - 1 and reply_markup is not None:
            await message.reply_text(chunk, reply_markup=reply_markup)
        else:
            await message.reply_text(chunk)


def extract_text_from_response(response) -> str:
    try:
        if hasattr(response, "output_text") and response.output_text:
            return response.output_text.strip()
    except Exception:
        pass

    try:
        texts = []
        for item in response.output:
            if getattr(item, "type", None) == "message":
                for content in getattr(item, "content", []):
                    if getattr(content, "type", None) == "output_text":
                        texts.append(content.text)
        final_text = "\n".join(texts).strip()
        if final_text:
            return final_text
    except Exception:
        pass

    return "No output returned."


def ask_ai(model: str, system_prompt: str, user_prompt: str) -> str:
    response = client.responses.create(
        model=model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return extract_text_from_response(response)


def is_story_list_request(text: str) -> bool:
    normalized = text.strip().lower()
    triggers = [
        "গল্পের লিস্ট দাও",
        "golper list dao",
        "story list",
        "story ideas",
        "golpo list",
        "গল্পের লিস্ট",
        "idea list",
    ]
    return any(trigger in normalized for trigger in triggers)


def is_number_only(text: str) -> bool:
    return bool(re.fullmatch(r"\d+", text.strip()))

# =========================
# AI FUNCTIONS
# =========================
def generate_story_ideas(user_input: str) -> str:
    user_prompt = f"""
User input:
{user_input}

Instructions:
- Follow the system rules exactly.
- Return only 10 numbered emotional puppy story ideas.
- Do not generate the full story.
- Keep the output clean and easy to read.
- Return only the final answer.
"""
    return ask_ai(STORY_MODEL, STORY_SYSTEM_PROMPT, user_prompt)


def generate_story_from_selected_idea(idea_number: int, ideas_text: str, lang: str) -> str:
    if lang == "bn":
        user_prompt = f"""
আগের generated story ideas:

{ideas_text}

User selected number: {idea_number}

Instructions:
- উপরের list থেকে {idea_number} নম্বর idea অনুযায়ী full story generate করো
- system rules exactly follow করো
- পুরো output শুধু বাংলা ভাষায় হবে
- English বা mixed language ব্যবহার করবে না
- শুধু final story দাও
"""
    else:
        user_prompt = f"""
Previously generated story ideas:

{ideas_text}

User selected number: {idea_number}

Instructions:
- Generate the full story based on idea number {idea_number}
- Follow the system rules exactly
- Output must be fully in English
- Do not use Bangla or mixed language
- Return only the final story
"""
    return ask_ai(STORY_MODEL, STORY_SYSTEM_PROMPT, user_prompt)


def complete_custom_story(user_story: str, lang: str) -> str:
    if lang == "bn":
        user_prompt = f"""
User custom story idea:
{user_story}

Instructions:
- The user gave a custom story idea, not a request for a list
- Convert it into a full emotional visual story
- Follow the same emotional structure and scene rules from the system prompt
- Keep it image-friendly and cinematic
- পুরো output শুধু বাংলা ভাষায় হবে
- English বা mixed language ব্যবহার করবে না
- শুধু final story দাও
"""
    else:
        user_prompt = f"""
User custom story idea:
{user_story}

Instructions:
- The user gave a custom story idea, not a request for a list
- Convert it into a full emotional visual story
- Follow the same emotional structure and scene rules from the system prompt
- Keep it image-friendly and cinematic
- Output must be fully in English
- Do not use Bangla or mixed language
- Return only the final story
"""
    return ask_ai(STORY_MODEL, STORY_SYSTEM_PROMPT, user_prompt)


def generate_scene_image_prompts(story: str, lang: str) -> str:
    user_prompt = f"""
Story script:
{story}

Instructions:
- Analyze the full story carefully
- Output must be fully in clean English
- Do not use Bangla or mixed language
- Maintain the exact same scene count as the story
- First generate Character Prompts
- Then generate Scene Image Prompts
- Each scene prompt must be a single paragraph
- Each image prompt must show only the starting frame of that scene
- Keep the prompts highly descriptive, cinematic, and AI-generation friendly
- Return only the final result
"""
    return ask_ai(IMAGE_MODEL, IMAGE_SYSTEM_PROMPT, user_prompt)


def clean_image_prompts(raw_image_prompts: str) -> str:
    user_prompt = f"""
Clean these image prompts and return only the cleaned final version.

Raw image prompts:
{raw_image_prompts}
"""
    return ask_ai(CLEANER_MODEL, IMAGE_CLEANER_SYSTEM_PROMPT, user_prompt)


def generate_scene_video_prompts(image_prompts: str, completed_story: str, lang: str) -> str:
    user_prompt = f"""
IMAGE PROMPTS:
{image_prompts}

STORY:
{completed_story}

Instructions:
- Analyze both the image prompts and the story carefully
- Output must be fully in clean English
- Do not use Bangla or mixed language
- Generate video prompts for the exact same number of scenes found in the image prompts
- Each video prompt must start from the image prompt start frame and move toward the immediate next action in the story
- Each scene must be one cinematic paragraph
- Keep the prompts highly descriptive, cinematic, and optimized for AI video tools
- Return only the final result
"""
    return ask_ai(VIDEO_MODEL, VIDEO_SYSTEM_PROMPT, user_prompt)


def clean_video_prompts(raw_video_prompts: str) -> str:
    user_prompt = f"""
Clean these video prompts and return only the cleaned final version.

Raw video prompts:
{raw_video_prompts}
"""
    return ask_ai(CLEANER_MODEL, VIDEO_CLEANER_SYSTEM_PROMPT, user_prompt)

# =========================
# HANDLERS
# =========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text(
        TEXTS["en"]["start"],
        reply_markup=language_keyboard()
    )
    return CHOOSING_LANGUAGE


async def language_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    context.user_data["lang"] = "bn" if query.data == "lang_bn" else "en"

    await query.message.reply_text(
        tr(context, "after_lang"),
        reply_markup=action_keyboard(context)
    )
    return WAITING_FOR_INPUT


async def story_input_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_input = (update.message.text or "").strip()

    if not user_input:
        await update.message.reply_text(tr(context, "invalid_input"))
        return WAITING_FOR_INPUT

    lang = get_lang(context)

    try:
        if is_story_list_request(user_input):
            await update.message.reply_text(tr(context, "working_ideas"))
            ideas_text = generate_story_ideas(user_input)
            context.user_data["story_ideas"] = ideas_text

            await send_long_text(
                update.message,
                tr(context, "ideas_title"),
                ideas_text,
                reply_markup=action_keyboard(context),
            )
            return WAITING_FOR_INPUT

        if is_number_only(user_input):
            idea_number = int(user_input)

            if idea_number < 1 or idea_number > 10:
                await update.message.reply_text(tr(context, "invalid_number"))
                return WAITING_FOR_INPUT

            ideas_text = context.user_data.get("story_ideas")
            if not ideas_text:
                await update.message.reply_text(tr(context, "missing_ideas"))
                return WAITING_FOR_INPUT

            await update.message.reply_text(tr(context, "working_story"))
            completed_story = generate_story_from_selected_idea(idea_number, ideas_text, lang)
            context.user_data["completed_story"] = completed_story

            await send_long_text(update.message, tr(context, "story_title"), completed_story)

            await update.message.reply_text(tr(context, "working_image"))
            raw_image_prompts = generate_scene_image_prompts(completed_story, lang)

            await update.message.reply_text(tr(context, "cleaning_image"))
            cleaned_image_prompts = clean_image_prompts(raw_image_prompts)

            context.user_data["raw_image_prompts"] = raw_image_prompts
            context.user_data["image_prompts"] = cleaned_image_prompts

            await send_long_text(update.message, tr(context, "image_title"), cleaned_image_prompts)

            await update.message.reply_text(tr(context, "working_video"))
            raw_video_prompts = generate_scene_video_prompts(cleaned_image_prompts, completed_story, lang)

            await update.message.reply_text(tr(context, "cleaning_video"))
            cleaned_video_prompts = clean_video_prompts(raw_video_prompts)

            context.user_data["raw_video_prompts"] = raw_video_prompts
            context.user_data["video_prompts"] = cleaned_video_prompts

            await send_long_text(
                update.message,
                tr(context, "video_title"),
                cleaned_video_prompts,
                reply_markup=action_keyboard(context),
            )
            return WAITING_FOR_INPUT

        await update.message.reply_text(tr(context, "working_story"))
        completed_story = complete_custom_story(user_input, lang)
        context.user_data["completed_story"] = completed_story

        await send_long_text(update.message, tr(context, "story_title"), completed_story)

        await update.message.reply_text(tr(context, "working_image"))
        raw_image_prompts = generate_scene_image_prompts(completed_story, lang)

        await update.message.reply_text(tr(context, "cleaning_image"))
        cleaned_image_prompts = clean_image_prompts(raw_image_prompts)

        context.user_data["raw_image_prompts"] = raw_image_prompts
        context.user_data["image_prompts"] = cleaned_image_prompts

        await send_long_text(update.message, tr(context, "image_title"), cleaned_image_prompts)

        await update.message.reply_text(tr(context, "working_video"))
        raw_video_prompts = generate_scene_video_prompts(cleaned_image_prompts, completed_story, lang)

        await update.message.reply_text(tr(context, "cleaning_video"))
        cleaned_video_prompts = clean_video_prompts(raw_video_prompts)

        context.user_data["raw_video_prompts"] = raw_video_prompts
        context.user_data["video_prompts"] = cleaned_video_prompts

        await send_long_text(
            update.message,
            tr(context, "video_title"),
            cleaned_video_prompts,
            reply_markup=action_keyboard(context),
        )

    except Exception as e:
        logger.exception("Generation failed: %s", e)
        await update.message.reply_text(f"{tr(context, 'error')}\n\n{str(e)}")

    return WAITING_FOR_INPUT


async def action_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    lang = get_lang(context)

    if query.data == "story_list":
        try:
            await query.message.reply_text(tr(context, "working_ideas"))
            ideas_text = generate_story_ideas("story list")
            context.user_data["story_ideas"] = ideas_text

            await send_long_text(
                query.message,
                tr(context, "ideas_title"),
                ideas_text,
                reply_markup=action_keyboard(context),
            )
        except Exception as e:
            logger.exception("Story list generation failed: %s", e)
            await query.message.reply_text(f"{tr(context, 'error')}\n\n{str(e)}")

        return WAITING_FOR_INPUT

    if query.data == "new_input":
        saved_lang = lang
        context.user_data.clear()
        context.user_data["lang"] = saved_lang

        await query.message.reply_text(
            tr(context, "new_input"),
            reply_markup=action_keyboard(context)
        )
        return WAITING_FOR_INPUT

    return WAITING_FOR_INPUT


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("Cancelled.")
    return ConversationHandler.END

# =========================
# MAIN
# =========================
def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            CHOOSING_LANGUAGE: [
                CallbackQueryHandler(language_handler, pattern=r"^lang_(bn|en)$"),
            ],
            WAITING_FOR_INPUT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, story_input_handler),
                CallbackQueryHandler(action_handler, pattern=r"^(story_list|new_input)$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app.add_handler(conv_handler)

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()