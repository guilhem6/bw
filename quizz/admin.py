from django.contrib import admin
from .models import Subject, Lecture, Question, Test, Quizz, QuizzMode, TimerMode, TrophyMode, SubjectTrophy, LectureTrophy, Animal, ImportTask, UserSettings, RequestLog, Language, SubjectImage, Tag, Video
# Register your models here.
admin.site.register(Subject)
admin.site.register(Lecture)
admin.site.register(Question)
admin.site.register(Test)
admin.site.register(Quizz)
admin.site.register(QuizzMode)
admin.site.register(TimerMode)
admin.site.register(TrophyMode)
admin.site.register(SubjectTrophy)
admin.site.register(LectureTrophy)
admin.site.register(Animal)
admin.site.register(ImportTask)
admin.site.register(UserSettings)
admin.site.register(RequestLog)
admin.site.register(Language)
admin.site.register(SubjectImage)
admin.site.register(Tag)
#admin.site.register(Video)

@admin.register(Video) 
class VideoAdmin(admin.ModelAdmin):
    exclude = ('questions',)