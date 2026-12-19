from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import os
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile

class Language(models.Model):
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=100)
    flag = models.ImageField(upload_to='flags/', blank=True, null=True)
    def __str__(self):
        return self.name
    
class Tag(models.Model):
    name = models.CharField(max_length=255, unique=True)
    major = models.BooleanField(default=False)
    icon = models.FileField(
        upload_to="tag_icons/",
        blank=True,
        null=True,
    )
    def __str__(self):
        return self.name

# Create your models here.
class Subject(models.Model):
    private = models.BooleanField(default=True)
    name = models.CharField(max_length = 255,default="")
    short_name = models.CharField(max_length = 100,default="",unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    description = models.CharField(max_length = 1023,default="", blank=True)
    creation_date = models.DateTimeField(null=True, default=None, blank=True)
    last_change_date = models.DateTimeField(null=True, default=None, blank=True)
    language = models.ForeignKey(Language, on_delete=models.SET_NULL, null=True)
    user_likes = models.ManyToManyField(User, related_name='quizz_user_likes_subject', blank=True)
    user_discards = models.ManyToManyField(User, related_name='quizz_user_discards_subject', blank=True)
    visitor_discards = models.JSONField(default=list, blank=True)
    visitor_likes = models.JSONField(default=list, blank=True)
    is_demo = models.BooleanField(default=False)
    tags = models.ManyToManyField(Tag, related_name='subject_tags',blank=True)
    image = models.ImageField(upload_to='subject_images',blank=True)
    #language = models.CharField(max_length=10, choices=[('en', 'English'), ('fr', 'Français')], default='en')

    def __str__(self):
        return self.name
    def as_dict(self):
        return {
            'image':'',
            'name': self.name,
            'short_name': self.short_name,
            'language':self.language.name if self.language else '',
            'trophies': '',
            'liked': '',
            #'discarded':''
        } 
    def as_dict_2(self):
        return {
            'image':'',
            'name': self.name,
            'short_name': self.short_name,
            'trophies': '',
            'language': self.language.name if self.language else '',
            'owner':self.user,
            'liked': '',
            #'discarded':''
        }
    def form(self):
        return ['Nom','ID']
    
#    def save(self, *args, **kwargs):
#        is_new = self.pk is None
#        if not is_new:
#            subjectTrophies = SubjectTrophy.objects.filter(subject=self)
#            for trophy in subjectTrophies:
#                trophy.mode.current = False
#                trophy.mode.save()
#        super().save(*args, **kwargs)

class Lecture(models.Model):
    name = models.CharField(max_length=255, default="")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, default=1)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    creation_date = models.DateTimeField(null=True, default=None, blank=True)
    last_change_date = models.DateTimeField(null=True, default=None, blank=True)
    content = models.TextField(default="", blank=True)
    image = models.ImageField(upload_to='images',blank=True)
    user_likes = models.ManyToManyField(User, related_name='quizz_user_likes', blank=True)
    user_discards = models.ManyToManyField(User, related_name='quizz_user_discards', blank=True)
    visitor_discards = models.JSONField(default=list, blank=True)
    visitor_likes = models.JSONField(default=list, blank=True)
    sources = models.JSONField(default=list, blank=True)
    tags = models.ManyToManyField(Tag, related_name='lecture_tags',blank=True )
    def __str__(self):
        return self.name

    def as_dict(self):
        return {'image':'','name': self.name,'trophies': '','liked': '','discarded':''}

#    def save(self, *args, **kwargs):
#        if self.user is None:
#            self.user = self.subject.user
#        self.subject.last_change_date = timezone.now()
#        is_new = self.pk is None
#        if not is_new:
#            subjectTrophies = SubjectTrophy.objects.filter(subject=self.subject)
#            for trophy in subjectTrophies:
#                trophy.mode.current = False
#                trophy.mode.save()
#        super().save(*args, **kwargs)


def question_image_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1]  # ex: .jpg, .png
    return f"images/img_{instance.pk}{ext}"

class Question(models.Model):
    question = models.CharField(max_length=1000, default="")
    answer = models.CharField(max_length=255, default="")
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, default=1)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    creation_date = models.DateTimeField(null=True, default=None, blank=True)
    last_change_date = models.DateTimeField(null=True, default=None, blank=True)
    suggestions = models.JSONField(default=list, blank=True)
    sources = models.JSONField(default=list, blank=True)

    def question_image_upload_to(self, filename):
        print("question_image_upload_to_2")
        ext = filename[-4:]#os.path.splitext(filename)[1]  # ex: .jpg, .png
        print(self.pk,ext)
        print(f"images/questions/img_{self.pk}{ext}")
        return f"images/questions/img_{self.pk}{ext}"
    image = models.ImageField(upload_to=question_image_upload_to, blank=True)

    def __str__(self):
        return self.question

    def as_dict(self):
        return {
            'image':'',
            'question': self.question,
            'answer': self.answer,
        }

    def save(self, *args, **kwargs):
        # User par défaut
        if self.user is None:
            self.user = self.lecture.subject.user

        self.last_change_date = timezone.now()
        self.lecture.last_change_date = timezone.now()
        self.lecture.subject.last_change_date = timezone.now()
        subjectTrophies = SubjectTrophy.objects.filter(subject=self.lecture.subject)
        for trophy in subjectTrophies:
            trophy.mode.current = False
            trophy.mode.save()
        lectureTrophies = LectureTrophy.objects.filter(lecture=self.lecture)
        for trophy in lectureTrophies:
            trophy.mode.current = False
            trophy.mode.save()

        is_new = self.pk is None
        super().save(*args, **kwargs)

        if self.image and is_new:
            ext = os.path.splitext(self.image.name)[1]
            new_name = f"images/questions/img_{self.pk}{ext}"

            if self.image.name != new_name:
                # Read existing file
                with default_storage.open(self.image.name, 'rb') as f:
                    content = f.read()

                # Save under new name
                default_storage.save(new_name, ContentFile(content))

                # Delete old file
                default_storage.delete(self.image.name)

                # Update DB path
                self.image.name = new_name
                super().save(update_fields=['image'])
            #ext = self.image.name[-4:]# os.path.splitext(self.image.name)[1]
            #new_name = f"images/questions/img_{self.pk}{ext}"
            #print(self.pk,ext)
            #if self.image.name != new_name:
            #    self.image.storage.save(new_name, self.image.file)
            #    self.image.storage.delete(self.image.name)
            #    self.image.name = new_name
            #    super().save(update_fields=['image'])


class TimerMode(models.Model):
    name = models.CharField(max_length = 255,default="")
    level = models.IntegerField(default=0)
    icon = models.CharField(max_length=100, default='bi-question-circle')
    def __str__(self):
        return self.name

class Test(models.Model):
    date = models.DateTimeField(null=True, default=None, blank=True)
    correct = models.BooleanField(default=False)
    question = models.ForeignKey(Question, on_delete=models.CASCADE, default=1)
    hints = models.BooleanField(default=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    visitor_id = models.CharField(max_length = 255,default=None,null=True)
    expected_answer = models.CharField(max_length=255, default="")
    given_answer = models.CharField(max_length=255, default="")
    timer = models.ForeignKey(TimerMode, on_delete=models.CASCADE, default=1)
    #answer_time = models.FloatField(null=True, default=None)
    sim_answers = models.BooleanField(default=False)

    def __str__(self):
        if self.correct:
            return f'Correct : {self.question}'
        else:
            return f'Incorrect : {self.question}'

    def as_dict(self):
        correct = 'NON'
        hints = 'NON'
        sim_answers = 'NON'
        if self.correct:
            correct = 'OUI'
        if self.hints:
            hints = 'OUI'
        if self.sim_answers:
            sim_answers = 'OUI'
        return {
            'date': self.date,
            'correct': correct,
            'hints': hints,
            'sim_answers':sim_answers,
            'timer':self.timer
        }

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)


class QuizzMode(models.Model):
    name = models.CharField(max_length = 255,default="")
    level = models.IntegerField(default=0)
    icon = models.CharField(max_length=100, default='❓')
    def __str__(self):
        return self.name

class Quizz(models.Model):
    name = models.CharField(max_length = 255,default="")
    questions = models.ManyToManyField(Question, related_name='quizz_questions')
    mode = models.ForeignKey(QuizzMode, on_delete=models.CASCADE, default=1)
    hints = models.BooleanField(default=True)
    current_question = models.ForeignKey(Question, on_delete=models.SET_NULL, null=True, default=None, related_name='current_question')
    #private = models.BooleanField(default=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    creation_date = models.DateTimeField(null=True, default=None, blank=True)
    last_change_date = models.DateTimeField(null=True, default=None, blank=True)
    timer = models.ForeignKey(TimerMode, on_delete=models.CASCADE, default=1)
    new_question_date = models.DateTimeField(null=True, default=None, blank=True)
    sim_answers = models.BooleanField(default=False)
    answers_count = models.IntegerField(default=0)
    correct_answers_count = models.IntegerField(default=0)
    initial_questions_count = models.IntegerField(default=0)
    #descr = models.CharField(max_length = 255,default="")
    topic_type = models.CharField(max_length = 255,default="")
    topic_id = models.IntegerField(default=0)
    complete = models.IntegerField(default=0)
    visitor_id = models.CharField(max_length = 255,default=None,null=True)

    def timeleft(self):
        duration = 30 if self.timer.name == '30s' else 60
        return duration - (timezone.now()-self.new_question_date).total_seconds()

    def timeout(self):
        if self.timer.name in ['30s', '60s']:
            duration = 30 if self.timer.name == '30s' else 60
            if self.timeleft()<=0:
                return True
        return False


    def __str__(self):
        return self.name + str(self.id)
    def as_dict(self):
        return {
            'name': self.name,
            'mode': self.mode.name,
            'timer':self.timer.name
        }
    def save(self, *args, **kwargs):
        self.last_change_date = timezone.now()
        super().save(*args, **kwargs)


class UserSettings(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    dark_mode = models.BooleanField(default=False)
    language = models.ForeignKey(Language, on_delete=models.SET_NULL, null=True, default=1)
    #language = models.CharField(max_length=10, choices=[('en', 'English'),('fr', 'Français'),('es', 'Español'),('de', 'Deutsch'),('it', 'Italiano'),('nl', 'Nederlands')], default='en')
    premium = models.BooleanField(default=False)
    money_spent = models.FloatField(default=0)
    def __str__(self):
        return f"Settings for {self.user.username}"
    

class Animal(models.Model):
    name = models.CharField(max_length = 255,default="",unique=True)
    timer = models.ForeignKey(TimerMode, on_delete=models.CASCADE, default=1)
    complete = models.BooleanField(default=True)
    #level : 0<=>50%normal, 1<=>80%normal, 2<=>50%perfect, 3<=>80%perfect, 4<=>50%error-free, 5<=>80%error-free, 6<=>100%
    level = models.IntegerField(default=0)
    is_lecture = models.BooleanField(default=True)

    def __str__(self):
        return self.name
    
class TrophyMode(models.Model):
    sim_answers = models.BooleanField(default=True)
    hints = models.BooleanField(default=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    current = models.BooleanField(default=True)
    animal = models.ForeignKey(Animal, on_delete=models.CASCADE, null=True)
    visitor_id = models.CharField(max_length = 255,default=None,null=True)
    def __str__(self):
        type_str = ""
        currency_str = ""
        
        if not self.current:
            currency_str = "ancient"
        sim_answers = self.sim_answers
        hints = self.hints
        if not sim_answers:
            if hints:
                type_str = "meticulous"
            else:
                type_str = "brilliant"
        elif not hints:
            type_str = "resourceful"
        return f"{currency_str} {type_str} {self.animal}"
    
class SubjectTrophy(models.Model):
    mode = models.OneToOneField(TrophyMode, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, null=True)
    description = models.CharField(max_length = 255,default="")
    origin = models.CharField(max_length = 255,default="")
    def __str__(self):
        return f"{self.mode.user}'s {self.mode} for the subject: {self.subject}"
    def save(self, *args, **kwargs):
        self.description = str(self.mode).title()
        self.origin = f'{self.subject.name}'
        super().save(*args, **kwargs)


class LectureTrophy(models.Model):
    mode = models.OneToOneField(TrophyMode, on_delete=models.CASCADE)
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE, null=True)
    description = models.CharField(max_length = 255,default="")
    origin = models.CharField(max_length = 255,default="")
    def __str__(self):
        return f"{self.mode} for the lecture: {self.lecture}"
    def save(self, *args, **kwargs):
        self.description = str(self.mode).title()
        self.origin = f'{self.lecture.name} from: {self.lecture.subject.name}'
        super().save(*args, **kwargs)

class ImportTask(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('done', 'Done'),
        ('error', 'Error'),
    ]
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    progress = models.IntegerField(default=0)  # en pourcentage
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    error_message = models.TextField(blank=True, null=True)

class RequestLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    method = models.CharField(max_length=10)
    path = models.TextField()
    query_params = models.JSONField(null=True, blank=True)
    user = models.ForeignKey(
        'auth.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )
    visitor_id = models.CharField(max_length=255, null=True, blank=True)
    status_code = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.method} {self.path} ({self.timestamp})"

class SubjectImage(models.Model):
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="images"
    )
    image = models.ImageField(upload_to="subjects/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_positive = models.BooleanField(default=True) 

    def __str__(self):
        if self.is_positive:
            state = "+"
        else:
            state = "-"
        return f"{state} for {self.subject.name}"

class Video(models.Model):
    questions = models.ManyToManyField(Question, related_name='video_questions')
    video_file = models.FileField(upload_to='videos/')
