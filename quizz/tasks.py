from background_task import background
from .models import Subject, Lecture, Question, User, ImportTask, Video
import pandas as pd
from io import BytesIO
from django.utils import timezone
import base64
import os
import uuid
import asyncio
import edge_tts
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS
from moviepy.editor import TextClip, CompositeVideoClip, AudioFileClip, concatenate_videoclips, ImageClip, VideoFileClip, ColorClip, concatenate_audioclips
import random
import requests
import numpy as np
from pexelsapi.pexels import Pexels
import platform
import glob
from django.db import connection
from django.conf import settings
if platform.system() != "Windows":
    import moviepy.config as mpconf
    mpconf.FFMPEG_BINARY = "/home/teqa0342/bin/ffmpeg"
import subprocess
MEDIA_DIR = os.path.join("brilliant-wings.com","mediafiles","videos")
TMP_DIR = "tmp"

@background(schedule=1)
def import_task(name, short_name, user_id, encoded_file_content,task_id,engine):
    print("import_task")
    user = User.objects.get(id=user_id)
    task = ImportTask.objects.get(pk=task_id)

    subject, created = Subject.objects.get_or_create(
        short_name=short_name,
        defaults={
            'name': name,
            'user': user,
            'creation_date': timezone.now(),
            'last_change_date': timezone.now(),
        }
    )

    file_content = base64.b64decode(encoded_file_content)

    
    xls = pd.ExcelFile(BytesIO(file_content), engine=engine)
    sheets = xls.sheet_names
    number_lectures = len(sheets)
    i=0
    for sheet_name in sheets:
        lecture, created = Lecture.objects.get_or_create(
            name=sheet_name,
            subject=subject,
            user=user,
            last_change_date=timezone.now()
        )
        if created:
            lecture.creation_date = timezone.now()
            lecture.save()

        df = pd.read_excel(xls, sheet_name=sheet_name, dtype=str, header=None)

        for _, row in df.iterrows():
            if pd.isna(row[0]) or pd.isna(row[1]):
                continue
            suggestions = []
            sources = []
            if len(row)>=2:
                for val in row[2:]:
                    if not pd.isna(val):
                        if len(val)>4 and val[:4]=="src:":
                            sources.append(val[4:])
                        else:
                            suggestions.append(val)
            Question.objects.get_or_create(
                question=row[0],
                answer=row[1],
                lecture=lecture,
                defaults={'creation_date': timezone.now()},
                suggestions=suggestions,
                sources = sources,
                user=user
            )
        i+=1
        print(i)
        task.progress = int(i / number_lectures * 100)
        task.save()
    task.status = 'done'
    task.progress = 100
    task.save()

# 🎤 Génération voix avec edge-tts
async def generate_voice(text, output_file, lang):
    voice = "en-GB-ThomasNeural"
    if lang == "fr":
        voice="fr-FR-HenriNeural"
    elif lang == "es":
        voice="es-ES-AlvaroNeural"
    elif lang == "de":
        voice="de-DE-KillianNeural"
    elif lang == "it":
        voice="it-IT-DiegoNeural"
    elif lang == "nl":
        voice="nl-NL-MaartenNeural"
    communicate = edge_tts.Communicate(text, voice=voice)
    await communicate.save(output_file)


# def create_scene(text, duration):
#     txt = TextClip(
#         text,
#         fontsize=60,
#         color='white',
#         size=(900, None),
#         method='caption',
#         font='Arial'
#     ).set_position(('center', 'center'))

#     return CompositeVideoClip([txt], size=(1080, 1920)).set_duration(duration)

def get_pexels_video(query):
    url = "https://api.pexels.com/v1/videos/search"
    
    params = {
        "key": "olpbJqCNcaDdBoXtAn6AUlIL761KglM0OcJFV7HgAm90DtaGeCfdbLOF",
        "query": query,
        "per_page": 10
    }

    if not params["key"]:
        print("pexels API key not set. Skipping video background.")
        return None

    response = requests.get(url, params=params)
    data = response.json()
    print(data)
    if not data["videos"]:
        return None

    # choisir une vidéo aléatoire
    video = random.choice(data["videos"])
    video_url = video["url"]

    return video_url

#download as named file
def download_video(url, media_dir, name):
    video_path = os.path.join(media_dir,'bg', f"{name}.mp4")

    response = requests.get(url, stream=True)
    with open(video_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    return video_path

def rounded_color_clip(size, color, radius):
    w, h = size

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle(
        [(0, 0), (w, h)],
        radius=radius,
        fill=color
    )

    return ImageClip(np.array(img))

def rounded_box_with_border(size, color, radius=20, border_color="black", border_width=10, opacity=1):
    w, h = size

    # Bordure (plus grande)
    outer = rounded_color_clip(
        size=(w + 2*border_width, h + 2*border_width),
        color=border_color,
        radius=radius + border_width
    )

    # Intérieur
    inner = rounded_color_clip(
        size=(w, h),
        color=color,
        radius=radius,
    ).set_position((border_width, border_width)).set_opacity(opacity)
    if opacity <1:
        return CompositeVideoClip([inner])
    else:
        return CompositeVideoClip([outer, inner])

def get_font_path():
    if platform.system() == "Windows":
        return "C:/Windows/Fonts/arialbd.ttf"
    else:  # Linux (o2switch, serveur, etc.)
        return "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"


def create_text_image(
    text,
    font_path,
    font_size=60,
    max_width=800,
    padding=20,
    line_spacing=10,
    text_color="black",
    bg_color=(0, 0, 0, 0)  # transparent
):
    font = ImageFont.truetype(font_path, font_size)

    # 🔹 Fonction pour mesurer largeur texte
    def get_text_width(text_line):
        bbox = font.getbbox(text_line)
        return bbox[2] - bbox[0]

    # 🔹 Word wrapping intelligent
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        test_line = current_line + (" " if current_line else "") + word
        if get_text_width(test_line) <= max_width - 2 * padding:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word

    if current_line:
        lines.append(current_line)

    # 🔹 Calcul hauteur totale
    line_heights = []
    for line in lines:
        bbox = font.getbbox(line)
        line_heights.append(bbox[3] - bbox[1])

    total_height = sum(line_heights) + (len(lines) - 1) * line_spacing + 2 * padding

    # 🔹 Création image
    img = Image.new("RGBA", (max_width, total_height), bg_color)
    draw = ImageDraw.Draw(img)

    y = padding
    for i, line in enumerate(lines):
        bbox = font.getbbox(line)
        line_width = bbox[2] - bbox[0]
        line_height = bbox[3] - bbox[1]

        # centrer horizontalement
        x = (max_width - line_width) // 2

        draw.text((x, y), line, font=font, fill=text_color)

        y += line_height + line_spacing

    return img

def create_scene(question, answers, video_id, scene_count, correct_position=None, duration=5, timer=False):
    """
    Crée une scène avec un panneau central blanc contenant la question et les réponses.
    
    Parameters:
        question (str): texte de la question
        answers (list[str]): liste des réponses (A, B, C, D)
        correct_position (int, optional): index de la réponse correcte (0-3)
        duration (float): durée de la scène en secondes
    """

    W, H = 1080, 1920
    
    # Taille du panneau central
    panel_width, panel_height = 900, 1800
    panel_x, panel_y = (W - panel_width) // 2, 250+(H - panel_height) // 2
    
    
    x_pos = panel_x + 30

    img = create_text_image(
        question,
        font_path=get_font_path(),
        font_size=60,
        max_width=800
    )
    loc = os.path.join(TMP_DIR,f"{video_id}_scene_{scene_count}_question_text.png")
    img.save(loc)

    question_clip = ImageClip(loc).set_position((x_pos, panel_y+20))
    
    # --- Réponses ---
    answer_clips = []
    answer_height = 160
    margin_top = H//2
    margin_between = 40
    
    for i, answer in enumerate(answers):
        # Couleur de la case
        if correct_position is not None and i == correct_position:
            box_color = (0, 200, 0)  # vert pour la réponse correcte
        else:
            box_color = (255, 255, 255)  # blanc
        
        y_pos = margin_top + i * (answer_height + margin_between)
        # Créer la case
        box = rounded_box_with_border(size=(panel_width - 60, answer_height), color=box_color, radius=20).set_position((x_pos, y_pos))

        img = create_text_image(
            answer,
            font_path=get_font_path(),
            font_size=60,
            max_width=800
        )
        loc = os.path.join(TMP_DIR,f"{video_id}_scene_{scene_count}_answer_{i}_text.png")
        img.save(loc)

        txt = ImageClip(loc).set_position((x_pos, y_pos))

        answer_clips.append(box)
        answer_clips.append(txt)

    if timer:
        # 📊 Barre de fond (gris)
        bar_width = 800
        bar_height = 40
        bar_x = (W - bar_width) // 2

        bar_bg = ColorClip((bar_width, bar_height), color=(100, 100, 100))\
            .set_position((bar_x, margin_top - 120))\
            .set_duration(duration)
        
    # Barre qui diminue (bleue)
        def make_bar_frame(t):
            remaining_ratio = max(0, 1 - t / duration)
            current_width = int(bar_width * remaining_ratio)

            frame = np.zeros((bar_height, bar_width, 3), dtype=np.uint8)
            frame[:, :current_width] = (0, 122, 255)

            return frame
        
        bar = ColorClip((bar_width, bar_height), color=(0,0,0))\
            .set_duration(duration)\
            .set_position((bar_x, margin_top - 120))\
            .set_make_frame(make_bar_frame)


        # Combiner panneau, question et réponses
        scene = CompositeVideoClip([bar_bg,bar, question_clip] + answer_clips, size=(1080, 1920)).set_duration(duration)
    else:
        scene = CompositeVideoClip([ question_clip] + answer_clips, size=(1080, 1920)).set_duration(duration)
    return scene

def create_intro_scene(nb_questions, theme, quiz_number, audio_intro, video_id, lang):
    if lang == "fr":
        text = f"{nb_questions} question{'s' if nb_questions>1 else ''} sur ... {theme.lower()}."
    else:
        text = f"{nb_questions} question{'s' if nb_questions>1 else ''} about ... {theme.lower()}."
    
    asyncio.run(generate_voice(text, audio_intro,lang))
    audio_intro_clip = AudioFileClip(audio_intro)
    text+=f" (n°{quiz_number})"
    img = create_text_image(
            text,
            font_path=get_font_path(),
            font_size=100,
            max_width=800
        )
    loc = os.path.join(TMP_DIR,f"{video_id}_intro_text.png")
    img.save(loc)

    text_clip = ImageClip(loc).set_position(('center', 'center'))
    duration = audio_intro_clip.duration
    
    scene = CompositeVideoClip([text_clip], size=(1080, 1920)).set_duration(duration)
    audio_intro_clip.close()
    return scene

def create_outro_scene(audio_outro, video_id, lang):
    if lang == "fr":
        text = f"Donne ton score en commentaire!"
    else:
        text = f"Share your score in the comments!"
    
    asyncio.run(generate_voice(text, audio_outro,lang))
    audio_outro_clip = AudioFileClip(audio_outro)
    img = create_text_image(
            f"{text} {'Apprends avec Brilliant Wings'if lang=='fr' else 'Learn with Brilliant Wings'}",
            font_path=get_font_path(),
            font_size=100,
            max_width=800
        )
    loc = os.path.join(TMP_DIR,f"{video_id}_outro_text.png")
    img.save(loc)

    text_clip = ImageClip(loc).set_position(('center', 'center'))
    duration = audio_outro_clip.duration

    scene = CompositeVideoClip([text_clip], size=(1080, 1920)).set_duration(duration)
    audio_outro_clip.close()
    return scene

def resize_cover(clip, W, H):
    clip_ratio = clip.w / clip.h
    target_ratio = W / H

    # On scale pour couvrir
    if clip_ratio > target_ratio:
        # vidéo trop large → on scale par hauteur
        clip = clip.resize(height=H)
    else:
        # vidéo trop haute → on scale par largeur
        clip = clip.resize(width=W)

    # Puis on crop au centre
    return clip.crop(
        x_center=clip.w / 2,
        y_center=clip.h / 2,
        width=W,
        height=H
    )

@background(schedule=1)
def create_video(quiz_number, questions, answers, sugg, theme,lang,bg_video_path=None):
    os.makedirs(MEDIA_DIR, exist_ok=True)
    n = len(questions)
    video_id = str(uuid.uuid4())
    audios_q = [os.path.join(TMP_DIR,f"{video_id}_audio_{i}_q.mp3") for i in range(n)]
    audios_a = [os.path.join(TMP_DIR,f"{video_id}_audio_{i}_a.mp3") for i in range(n)]

    audio_intro = os.path.join(TMP_DIR,f"{video_id}_intro.mp3")
    scenes = [create_intro_scene(n, theme, quiz_number, audio_intro, video_id, lang)]
    #os.remove(audio_intro)

    output_video = os.path.join(settings.MEDIA_ROOT,"videos",f"{video_id}.mp4")
    #timer_clip = AudioFileClip(os.path.join(MEDIA_DIR,"elements","tick_tick.wav")).set_duration(5)
    #okay_clip = AudioFileClip(os.path.join(MEDIA_DIR,"elements","okay.wav")).set_duration(0.8)

    scene_count=0
    for question, correct, suggestions, audio_q, audio_a in zip(questions, answers, sugg, audios_q, audios_a):
    # 🎤 Générer audio (async)
        correct_position = random.randint(0, len(suggestions))
        suggestions.insert(correct_position, correct)
        asyncio.run(generate_voice(question, audio_q,lang))
        asyncio.run(generate_voice(correct, audio_a,lang))

        # 🎬 Charger audio
        audio_q_clip = AudioFileClip(audio_q)
        audio_a_clip = AudioFileClip(audio_a)

        # 🎬 Texte réponses
        #answers_text = "\n".join(suggestions)

        # 🎬 Scènes
        scenes.append(create_scene(question, suggestions, video_id, scene_count, duration=audio_q_clip.duration))#.set_audio(audio_q_clip))
        scenes.append(create_scene(question, suggestions, video_id, scene_count, duration=5, timer=True))#.set_audio(timer_clip))
        scenes.append(create_scene(question, suggestions, video_id, scene_count, correct_position=correct_position, duration=audio_a_clip.duration+0.8+0.10))#.set_audio(concatenate_audioclips([okay_clip,audio_a_clip])))
        audio_q_clip.close()
        audio_a_clip.close()
        #os.remove(audio_q)
        #os.remove(audio_a)
        scene_count+=1

    audio_outro = os.path.join(TMP_DIR,f"{video_id}_outro.mp3")
    scenes.append(create_outro_scene(audio_outro, video_id, lang))
    #os.remove(audio_outro)

    final_video = concatenate_videoclips(scenes)

    W, H = 1080, 1920
    total_duration = sum(scene.duration for scene in scenes)
    # Taille du panneau central
    panel_width, panel_height = 900, 1300
    panel_color = (255, 255, 255)  # blanc
    panel_x, panel_y = (W - panel_width) // 2, (H - panel_height) // 2
    
    # Créer le panneau blanc
    panel = rounded_box_with_border(size=(panel_width, panel_height), color=panel_color, opacity=0.7).set_duration(total_duration).set_position((panel_x,panel_y))

    bw_image = ImageClip(os.path.join(MEDIA_DIR,"elements","bwpp.png")).set_duration(total_duration).set_position(("center", 40)).resize((250,250))
    if bg_video_path:
        clips = []
        for p in bg_video_path:
            try:
                clip = VideoFileClip(p,audio=False)
                clips.append(clip)
            except Exception as e:
                print(f"Error loading video {p}: {e}")
        clips = [resize_cover(c, W, H) for c in clips]
        if len(clips)>1:
            bg = concatenate_videoclips(clips).loop(duration=total_duration).resize((W, H))
            final_video = CompositeVideoClip([
                bg, panel, bw_image,
                final_video.set_position("center")
            ])
        else:
            final_video = CompositeVideoClip([
            panel, bw_image,
            final_video.set_position("center")
        ])
    else:
        final_video = CompositeVideoClip([
            panel, bw_image,
            final_video.set_position("center")
        ])


    # Étape 2 : Audio seul
    # === 1. Construire la liste ordonnée des fichiers audio avec leurs durées ===
    audio_files = []  # liste de (fichier, durée_en_secondes)

    # Intro
    audio_files.append((audio_intro, scenes[0].duration))

    for i, (question_object, audio_q, audio_a) in enumerate(zip(questions, audios_q, audios_a)):
        audio_q_clip = AudioFileClip(audio_q)
        audio_a_clip = AudioFileClip(audio_a)
        okay_duration = 0.8

        # Scène question
        audio_files.append((audio_q, audio_q_clip.duration))
        # Scène timer (tick_tick.wav)
        audio_files.append((os.path.join(MEDIA_DIR, "elements", "tick_tick.mp3"), 5.0))
        # Scène réponse (okay + audio_a)
        audio_files.append((os.path.join(MEDIA_DIR, "elements", "okay.mp3"), okay_duration))
        audio_files.append((audio_a, audio_a_clip.duration))
        #audio_files.append((os.path.join(MEDIA_DIR,"elements","250-milliseconds-of-silence.mp3"),0.25))

        audio_q_clip.close()
        audio_a_clip.close()

    # Outro
    audio_files.append((audio_outro, scenes[-1].duration))

    # === 3. Assembler l'audio avec ffmpeg directement ===
    # Créer un fichier texte de concat pour ffmpeg
    concat_list_path = os.path.join(TMP_DIR, f"{video_id}_concat.txt")
    audio_merged = os.path.join(TMP_DIR, f"{video_id}_audio.aac")

    with open(concat_list_path, "w") as f:
        for audio_path, duration in audio_files:
            # ffmpeg concat demande le chemin absolu
            f.write(f"file '{os.path.abspath(audio_path)}'\n")
            f.write(f"duration {duration}\n")
    ffmpeg_bin = "/home/teqa0342/bin/ffmpeg"
    subprocess.run([
        ffmpeg_bin, "-y",
        "-threads", "1",
        "-f", "concat",
        "-safe", "0",
        "-i", os.path.abspath(concat_list_path),
        "-c:a", "aac",
        "-threads", "1",
        os.path.abspath(audio_merged)
    ], check=True)
    
    muted_video = final_video.without_audio()
    muted_video_path = os.path.join(TMP_DIR, f"{video_id}_muted.mp4")
    
    muted_video.write_videofile(
        muted_video_path,
        fps=24,
        codec="libx264",
        threads=1,
        audio_codec="aac",
        preset="ultrafast",
        ffmpeg_params=["-threads", "1"]
    )

    print("AUDIO EXISTS:", os.path.exists(audio_merged))
    print("VIDEO EXISTS:", os.path.exists(muted_video_path))
    print("OUTPUT DIR EXISTS:", os.path.exists(os.path.dirname(output_video)))

    
    # Étape 3 : Fusion avec 1 thread
    result = subprocess.run([
        ffmpeg_bin, "-y",
        "-threads", "1",
        "-i", os.path.abspath(muted_video_path),
        "-i", os.path.abspath(audio_merged),
        "-c:v", "copy",      # re-encoder au lieu de copy
        "-preset", "ultrafast", # minimal CPU/mémoire
        "-crf", "23",
        "-c:a", "aac",
        "-shortest",
        os.path.abspath(output_video)
    ], capture_output=True, text=True, check=True)

    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)

    #Remove everything in tmp folder that begins with video_id
    for f in os.listdir(TMP_DIR):
        if f.startswith(video_id):
            os.remove(os.path.join(TMP_DIR, f))
    connection.close()
    video = Video.objects.create(video_file=str(output_video).replace(str(settings.MEDIA_ROOT), ""))
    video.questions.set(Question.objects.filter(question=question))
    video.save()

    print(f"Video created: {output_video}")



def video_task(id):
    print("video_task")
    lecture = Lecture.objects.get(id=id)
    questions = Question.objects.filter(lecture__id=id).order_by('?')
    tags_subject = lecture.subject.tags.all()
    tags_lecture = lecture.tags.all()
    all_tags = list(tags_subject) + list(tags_lecture)
    sorted_tags = sorted(set([tag.name for tag in all_tags]))
    pexels_query = " ".join(sorted_tags)
    video_name = "_".join(sorted_tags)
    #if the background video already exists, reuse it
    bg_video_path = glob.glob(os.path.join("mediafiles","videos", 'bg', f"{video_name}_*.*"))
    
    #return None
    if len(bg_video_path)==0:
        pexel = Pexels('olpbJqCNcaDdBoXtAn6AUlIL761KglM0OcJFV7HgAm90DtaGeCfdbLOF')
        
        if pexels_query.strip() == "":
            pexels_query = "abstract background"
        search_videos = pexel.search_videos(query=pexels_query, orientation='', size='', color='', locale='', page=1, per_page=15)["videos"]
        if search_videos:
            videos_chosen = random.sample(search_videos, 3)
            # Choisir la meilleure qualité (ou la première)
            i = 0
            for video_chosen in videos_chosen:
                video_files = video_chosen["video_files"]

                # Exemple : prendre la vidéo avec la meilleure résolution
                best_video = max(video_files, key=lambda x: x.get("width", 0))

                video_url = best_video["link"]

                # Déterminer l'extension (mp4 en général)
                ext = video_url.split(".")[-1].split("?")[0]

                # Construire le chemin
                #save_dir = os.path.join(os.path.abspath(MEDIA_DIR), "bg")
                #os.makedirs(os.path.join("mediafiles","videos", 'bg'), exist_ok=True)

                file_path = os.path.join(os.path.join("mediafiles","videos", 'bg'), f"{video_name}_{i}.{ext}")

                # Télécharger
                response = requests.get(video_url, stream=True)
                response.raise_for_status()

                with open(file_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

                print(f"Vidéo téléchargée : {file_path}")
                bg_video_path.append(file_path)
                i+=1
    else:
        if len(bg_video_path)>3:
            bg_video_path = random.sample(bg_video_path, 3)
    questions_per_video = 5
    max_videos = 10
    print("bg_video_path", bg_video_path)
    nb_videos = 0
    questions_for_video = []
    for question in questions:
        if len(question.suggestions) >= 1 :
            questions_for_video.append(question)
            if len(questions_for_video) >= questions_per_video:
                questions_text = []
                answers = []
                suggestions = []
                for question_object in questions_for_video:
                    questions_text.append(question_object.question)
                    answers.append(question_object.answer)
                    sugg = question_object.suggestions.copy()
                    random.shuffle(sugg)
                    suggestions.append(sugg)
                nb_videos += 1
                create_video(nb_videos, questions_text, answers, suggestions ,theme=lecture.name,lang=lecture.subject.language.code, bg_video_path=[os.path.join("brilliant-wings.com",path) for path in bg_video_path] if len(bg_video_path)>0 else None)
                
                if nb_videos >= max_videos:    
                    break
                questions_for_video = []