from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from .models import Subject, Lecture, Question, Test, Quizz, QuizzMode, UserSettings, TimerMode, TrophyMode, SubjectTrophy, LectureTrophy, Animal, ImportTask, SubjectImage, Tag, Language, RequestLog, User
from .forms import ImportExcelForm, SubjectFilterForm, LectureFilterForm, QuestionFilterForm, QuizzFilterForm, SubjectUpdateForm, LectureUpdateForm, QuestionUpdateForm, QuizzUpdateForm, CreateQuizzForm, UserSettingsForm, QuestionGenerationForm, CatalogFilterForm, TrophyFilterForm
from .tasks import import_task, video_task
import random
from .utils import *
from django.utils import timezone, translation
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext as _2
import pandas as pd
from django.http import HttpResponse
from io import BytesIO
from django.http import JsonResponse
from openai import OpenAI
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.template.loader import render_to_string
from django.db.models import Q, Case, When, Value, IntegerField, Count
import copy
from datetime import timedelta
import os
client = OpenAI(
    api_key=os.environ.get('OPENAI_KEY')



# Create your views here.
def index(request):
    user = request.user
    major_tags =Tag.objects.filter(major=True).order_by('name')
    tags =Tag.objects.filter(major=False).order_by('name')
    languages = Language.objects.all()
    demo_lectures, there_are_more = get_demo_lectures(request)
    context = {"demo_lectures":demo_lectures,
               "there_are_more": there_are_more,
               "user":user,
               "meta_description":_("Discover Brilliant Wings, the ultimate platform to create, share, and practice quizzes. Enhance your learning experience with personalized quizzes!"),
               "title":_("Your quiz generation platform") if user.is_anonymous else None,
               "tags":tags,
               "major_tags":major_tags,
               "languages":languages}
    return render(request,'quizz/index.html',context)
    #else:
    #    return render(request,'quizz/index.html',context)

def filter_demo_lectures(request):
    tag_ids = request.GET.getlist("tags[]")
    liked = request.GET.getlist("liked")
    discarded = request.GET.getlist("discarded")
    card_amount = int(request.GET.get("card_amount", 20))
    languageId = int(request.GET.get("language",0))
    likeFilter = True if liked else False
    discardFilter = True if discarded else False

    demo_lectures, there_are_more = get_demo_lectures(request,card_amount=card_amount,tag_ids=tag_ids,likeFilter=likeFilter,discardFilter=discardFilter, languageId = languageId)
    print(len(demo_lectures))
    html = render_to_string(
        "quizz/object_content/demo_lecture_cards.html",
        {"demo_lectures": demo_lectures,
         "there_are_more": there_are_more},
        request=request
    )
    
    return JsonResponse({"html": html})

def get_demo_lectures(request,card_amount=20,tag_ids=[],likeFilter=False,discardFilter=False, languageId = None):
    user = request.user
    if user.is_anonymous :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    lectures = Lecture.objects.filter(subject__private=False)
    if tag_ids:
        tag_ids = [int(t) for t in tag_ids]

    for tag_id in tag_ids:
        lectures = lectures.filter(
            Q(tags__id=tag_id) | Q(subject__tags__id=tag_id)
        )
    if languageId:
        lectures = lectures.filter(subject__language_id=languageId)

        # AND entre tous les tags
        

    if request.user.is_anonymous:
        if likeFilter:
            lectures = lectures.filter(Q(visitor_likes__contains=visitor_id))
        if discardFilter:
            lectures = lectures.filter(Q(visitor_discards__contains=visitor_id))
        there_are_more = lectures.count() > card_amount
        lectures = lectures.annotate(
            is_liked=Case(
                When(visitor_likes__contains=visitor_id, then=Value(2)),
                default=Value(0),
                output_field=IntegerField()
            ),
            is_discarded=Case(
                When(visitor_discards__contains=visitor_id, then=Value(1)),
                default=Value(0),
                output_field=IntegerField()
            ),
            like_count = Count('user_likes', distinct=True),
            matching_language=Case(When(subject__language__code=translation.get_language(), then=Value(1)),
                default=Value(0),
                output_field=IntegerField())
        ).order_by(
            'is_discarded',
            '-is_liked',            # prioritaire
            '-matching_language',
            '-like_count',          # popularité
        )[:card_amount]
    else:
        if likeFilter:
            lectures = lectures.filter(Q(user_likes__id=user.id))
        if discardFilter:
            lectures = lectures.filter(Q(user_discards__id=user.id))
        there_are_more = lectures.count() > card_amount
        lectures = lectures.annotate(
            is_liked=Case(
                When(user_likes=user, then=Value(2)),
                default=Value(0),
                output_field=IntegerField()
            ),
            is_discarded=Case(
                When(user_discards=user, then=Value(2)),
                default=Value(0),
                output_field=IntegerField()
            ),
            like_count = Count('user_likes', distinct=True),
            matching_language=Case(When(subject__language__code=translation.get_language(), then=Value(1)),
                default=Value(0),
                output_field=IntegerField())
        ).order_by(
            'is_discarded',
            '-is_liked',            # prioritaire
            '-matching_language',
            '-like_count',          # popularité
        )[:card_amount]
    demo_lectures=[]
    for lecture in lectures:
        trophies=None
        if user.is_authenticated:
            trophies = LectureTrophy.objects.filter(lecture=lecture,mode__user=user)
        else :
            trophies = LectureTrophy.objects.filter(lecture=lecture,mode__visitor_id=visitor_id)
        if trophies.count():
            first_trophy = dict_trophy(trophies[0])
        else:
            first_trophy = None
        
        
        demo_lectures.append({'lecture':lecture,'first_trophy':first_trophy,'liked':lecture.is_liked,'discarded':lecture.is_discarded,'tags':lecture.subject.tags.all()})
    return demo_lectures, there_are_more
    
def contact(request):
    context = {"title": _("Contact Us"),
               "meta_description": _("Get in touch with the Brilliant Wings team. We're here to help with any questions or support you need.") }
    return render(request,'quizz/contact.html',context)

def premium_offer(request):
    context = {"title": _("Premium offer"),
               "meta_description": _("Unlock the full potential of Brilliant Wings with our Premium offer. Enjoy exclusive features, advanced quiz options, and enhanced learning tools to elevate your experience.") }
    return render(request,'quizz/premium_offer.html',context)

# Utilisation de la fonction prepare_render_context dans vos vues
def catalogue(request):
    user = request.user
    if user.is_anonymous :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    
    filterForm = CatalogFilterForm(request.GET)
    subjects = Subject.objects.filter(private=False)
    tests = Test.objects.filter(question__lecture__subject__in=subjects)
    if filterForm.is_valid():
        subjects = filterForm.filter_queryset(subjects)
    info = {_('Amount of subjects'):subjects.count(),
        _('Amount of lectures'):Lecture.objects.filter(subject__in=subjects).count(),
        _('Amount of questions'):Question.objects.filter(lecture__subject__in=subjects).count()}
    if user.is_authenticated:
        
        info, chart = get_info_chart(request,info,tests)
    else :
        info = None
        chart = None
    
    subjects = paginate_children(request,subjects)
    for subject in subjects:
        if user.is_anonymous:
            trophies_children = SubjectTrophy.objects.filter(mode__visitor_id=visitor_id,subject=subject)
            subject.liked = visitor_id in subject.visitor_likes
        else:
            trophies_children = SubjectTrophy.objects.filter(mode__user=user,subject=subject)
            subject.liked = subject.user_likes.filter(id=user.id).exists()
        subject.trophies = (dict_trophy(trophy) for trophy in trophies_children)
    fields = {'image':_('Image'),'name':_('Name'),'short_name':_('ID'),'trophies':_('Trophies'), 'language':_('Language'),'owner':_('Owner'),'liked':_('Liked')}
    action = 'catalogue'
    title = _('Subject Catalog')
    meta_description = _('Explore our extensive subject catalog on Brilliant Wings. Discover a variety of subjects created by our community, containing lectures and questions to enhance your learning experience.')
    context = prepare_render_context(action, filterForm, subjects, request, fields, childurl='subject', gameurl=None, property=False, info=info, catalog=True,title=title,meta_description=meta_description)
    return update_page(request,chart,action,context) 

def subjects(request):
    user = request.user

    if user.is_anonymous:
        return redirect('login')
    
    filterForm = SubjectFilterForm(request.GET)
    subjects = Subject.objects.filter(user=user)
    addForm = SubjectUpdateForm()
    tests = Test.objects.filter(question__lecture__subject__user=user)
    
    if filterForm.is_valid():
        subjects = filterForm.filter_queryset(subjects)
    if request.method == 'POST':
        if request.POST['action'] == 'add':
            addForm = SubjectUpdateForm(request.POST,request.FILES)
            if addForm.is_valid():
                subject_obj = addForm.save(commit=False)
                subject_obj.creation_date = timezone.now()
                subject_obj.last_change_date = timezone.now()
                subject_obj.user = user
                subject_obj.save()
                message_added(request,subject_obj.name,'La nouvelle matière')
    
    info = {_('Amount of subjects'):subjects.count(),
            _('Amount of lectures'):Lecture.objects.filter(user=user).count(),
            _('Amount of questions'):Question.objects.filter(user=user).count()}
    chart= None
    if tests.count():
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            info, chart = get_info_chart(request,info,tests)
        else:
            chart = get_scores([])
    
    gameurl = 'game_start' if subjects.count() else None
    subjects = paginate_children(request,subjects)
    for subject in subjects:
        trophies_children = SubjectTrophy.objects.filter(mode__user=user,subject=subject)
        subject.trophies = (dict_trophy(trophy) for trophy in trophies_children)
        subject.liked = subject.user_likes.filter(id=user.id).exists()
        subject.discarded = subject.user_discards.filter(id=user.id).exists()
    title = _('My Subjects')
    meta_description = _('Manage your subjects on Brilliant Wings. Create, edit, and organize your learning materials with ease. Start enhancing your knowledge today!')
    fields = {'image':_('Image'),'name':_('Name'),'short_name':_('ID'),'language':_('Language'),'trophies':_('Trophies'),'liked':_('Liked')}
    action = 'subjects'

    empty_message = _('Create your first subject in the other actions section!')
    context = prepare_render_context(action, filterForm, subjects, request, fields, childurl='subject', gameurl=gameurl, addForm = addForm, chart=chart,property=False,info=info,empty_message=empty_message,title=title,meta_description=meta_description)
    return update_page(request,chart,action,context)
    
def subject(request, id):
    user = request.user
    if user.is_anonymous :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    
    filterForm = LectureFilterForm(request.GET)
    subject = get_object_or_404(Subject, pk=id)

    # Vérifier les conditions d'accès
    if subject.private and user != subject.user:
        return forbidden_request()
    
    lectures = Lecture.objects.filter(subject_id=id)
    updateForm = SubjectUpdateForm(instance=subject)
    addForm = LectureUpdateForm()

    questions = Question.objects.filter(lecture__in=lectures)
    tests = Test.objects.none()
    if user.is_authenticated: 
        tests = Test.objects.filter(question__in=questions, user=user)

    if filterForm.is_valid():
        lectures = filterForm.filter_queryset(lectures)

    if request.method == 'POST':
        if request.POST['action'] == 'update':
            updateForm = SubjectUpdateForm(request.POST, request.FILES, instance=subject)
            if updateForm.is_valid():
                updateForm.save()
                message_modification(request,subject.name)
        elif request.POST['action'] == 'add':
            addForm = LectureUpdateForm(request.POST, request.FILES)
            if addForm.is_valid():
                lecture_obj = addForm.save(commit=False)
                lecture_obj.subject = subject
                lecture_obj.creation_date = timezone.now()
                lecture_obj.last_change_date = timezone.now()
                lecture_obj.user = user
                lecture_obj.save()
                message_added(request,lecture_obj.name,_('Le nouveau chapitre'))

    info = {_('User'):user,
            _('Subject'):subject,
            _('Amount of lectures'):lectures.count(),
            _('Amount of questions'):questions.count(),
            _('Creation date'):subject.creation_date,
            _('Last update'):subject.last_change_date}
    print(tests.count())
    if user.is_authenticated and tests.count()!=0:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            info, chart = get_info_chart(request,info,tests)
        else:
            chart = get_scores([])
    else:
        chart = None
    gameurl = 'game_start' if lectures.count() else None
    lectures = paginate_children(request,lectures)
    for lecture in lectures:
        if user.is_anonymous:
            trophies_children = LectureTrophy.objects.filter(mode__visitor_id=visitor_id,lecture=lecture)
            lecture.liked = visitor_id in lecture.visitor_likes
            lecture.discarded = visitor_id in lecture.visitor_discards
        else:
            trophies_children = LectureTrophy.objects.filter(mode__user=user,lecture=lecture)
            lecture.liked = lecture.user_likes.filter(id=user.id).exists()
            lecture.discarded = lecture.user_discards.filter(id=user.id).exists()
        lecture.trophies = (dict_trophy(trophy) for trophy in trophies_children)
    
    fields = {'image':_('Image'),'name':_('Nom'),'trophies':_('Trophies'),'liked':_('Liked'),'discarded':_('Discarded')}
    action = 'subject'
    
    if user.is_anonymous:
        trophies = SubjectTrophy.objects.filter(mode__visitor_id=visitor_id,subject=subject)
    else:
        trophies = SubjectTrophy.objects.filter(mode__user=user,subject=subject)
    empty_message = _('Add a lecture on this subject in the other actions section.')
    title = subject.name
    meta_description = subject.description if subject.description else _("Learn more about ") + subject.name + _(" on Brilliant Wings.")
    context = prepare_render_context(action, filterForm, lectures, request, fields, object=subject, childurl='lecture', gameurl=gameurl, deleteurl='delete_subject', updateForm=updateForm, addForm=addForm,parenturl='subjects', chart=chart, info=info, trophies=trophies, empty_message=empty_message, title=title, meta_description=meta_description)
    context.update({'export':True})
    return update_page(request,chart,action,context)

def lecture(request,id):
    user = request.user
    if user.is_anonymous :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    filterForm = QuestionFilterForm(request.GET)
    lecture = get_object_or_404(Lecture, pk=id)

    # Vérifier les conditions d'accès
    subject = lecture.subject
    if subject.private and user != subject.user:
        return forbidden_request()
    questions = Question.objects.none()
    tests = Test.objects.none()
    updateForm = None
    addForm = None
    if user.is_authenticated:
        questions = Question.objects.filter(lecture_id=id, user=user)
        updateForm = LectureUpdateForm(instance=lecture)
        addForm = QuestionUpdateForm()

        tests = Test.objects.filter(question__in=questions,user=user)

        if request.method == 'POST':
            if request.POST['action'] == 'update':
                updateForm = LectureUpdateForm(request.POST, request.FILES, instance=lecture)
                if updateForm.is_valid():
                    updateForm.save()
                    message_modification(request,lecture.name)
                else:
                    print(updateForm.errors)
            elif request.POST['action'] == 'add':
                addForm = QuestionUpdateForm(request.POST,request.FILES)
                if addForm.is_valid():
                    question_obj = addForm.save(commit=False)  # ne sauve pas encore en DB
                    question_obj.lecture = lecture
                    question_obj.user = user
                    question_obj.creation_date = timezone.now()
                    question_obj.save()
                    message_added(request,question_obj.question,'La nouvelle question')

    if filterForm.is_valid():
        questions = filterForm.filter_queryset(questions)
    info={_('User'):user,
          _('Subject'):lecture.subject,
          _('Lecture'):lecture,
          _('Amount of questions'):questions.count(),
          _('Creation date'):lecture.creation_date,
          _('Last update'):lecture.last_change_date}
    if user.is_authenticated and tests.count()!=0:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            info, chart = get_info_chart(request,info,tests)
        else:
            chart = get_scores([])
    else:
        chart = None
    gameurl = 'game_start' if Question.objects.filter(lecture__id=id).count() else None
    questions = paginate_questions(request,questions)
    fields = {'image':_('Image'),'question':_('Question'),'answer':_('Réponse')}
    action = 'lecture'
    if user.is_anonymous:
        trophies = LectureTrophy.objects.filter(mode__visitor_id=visitor_id,lecture=lecture)
    else:
        trophies = LectureTrophy.objects.filter(mode__user=user,lecture=lecture)
    empty_message = None
    if user.is_authenticated and user==lecture.user:
        empty_message = _('Add a question on your lecture in the other actions section.')
    title = lecture.name
    meta_description = lecture.content[:160] if lecture.content else _("Learn more about ") + lecture.name + _(" from the lecture ") + lecture.subject.name + _(" on Brilliant Wings, and enhance your knowledge with engaging quizzes and educational resources.")
    context = prepare_render_context(action,
                                     filterForm,
                                     questions,
                                     request,
                                     fields,
                                     object=lecture,
                                     childurl='question',
                                     deleteurl='delete_lecture',
                                     gameurl = gameurl,
                                     updateForm=updateForm,
                                     addForm=addForm,
                                     sort_by='question',
                                     parent=lecture.subject,
                                     parenturl='subject',
                                     chart=chart,
                                     info=info,
                                     trophies=trophies,
                                     empty_message=empty_message,
                                     title=title,
                                     meta_description=meta_description)
    context.update({'generate':True})
    return update_page(request,chart,action,context)

def question(request,id):
    user = request.user
    question = get_object_or_404(Question, pk=id)
    tests = Test.objects.filter(question_id=id,user=user)

    if user.is_anonymous:
        return redirect('login')

    # Vérifier les conditions d'accès
    subject = question.lecture.subject
    if subject.private and user != subject.user:
        return forbidden_request()
    
    
    if request.method == 'POST':
        if request.POST['action'] == 'update':
            updateForm = QuestionUpdateForm(request.POST, request.FILES, instance=question)
            if updateForm.is_valid():
                #question.question = updateForm.cleaned_data['question']
                #question.answer = updateForm.cleaned_data['answer']
                #question.image = updateForm.cleaned_data['image']
                #question.save()
                updateForm.save()
                message_modification(request,question.question)
    updateForm = QuestionUpdateForm(instance=question)
    info={_('User'):user,
          _('Subject'):question.lecture.subject,
          _('Lecture'):question.lecture,
          _('Question'):question.question,
          _('Answer'):question.answer,
          _('Creation date'):question.creation_date,
          _('Last update'):question.last_change_date}
    if user.is_authenticated and tests.count()!=0:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            info, chart = get_info_chart(request,info,tests)
        else:
            chart = get_scores([])
    else:
        chart=None
    tests = paginate_tests(request,tests)
    fields = {'date':_('Date'),'correct':_('Success'),'hints':_('Hints'),'sim_answers':_('Similar answers'),'timer':_('Timer')}
    action = 'question'
    title = _('Question editing')
    empty_message = _('You did not practice this question yet.')
    context = prepare_render_context(action,
                                     children=tests,
                                     request=request,
                                     fields=fields,
                                     object=question,
                                     childurl='test',
                                     deleteurl='delete_question',
                                     updateForm=updateForm,
                                     sort_by='date',
                                     parent=question.lecture,
                                     parenturl='lecture',
                                     chart=chart,
                                     info=info,
                                     empty_message = empty_message,
                                     title=title)
    return update_page(request,chart,action,context)

def test(request,id):
    test = get_object_or_404(Test,pk=id)

    # Vérifier les conditions d'accès
    subject = test.question.lecture.subject
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if subject.private and user != subject.user:
        return forbidden_request()
    

    info = {_('User'):user,
          _('Subject'):test.question.lecture.subject,
          _('Lecture'):test.question.lecture,
          _('Question'):test.question.question,
          _('Correct'):test.correct,
          _('Expected answer'):test.expected_answer,
          _('Given answer'):test.given_answer,
          _('Hints'):test.hints,
          _('Timer'):test.timer.name,
          _('Similar answers'):test.sim_answers,
          _('Date'):test.date
          }
    context = prepare_render_context('test',
                                     request=request,
                                     object=test,
                                     parent=test.question,
                                     parenturl='question',
                                     gameurl=None,
                                     info=info)
    return render(request, 'quizz/test.html', context)

def delete_subject(request, id):
    subject = get_object_or_404(Subject, id=id)

    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if subject.private and user != subject.user:
        return forbidden_request()
    
    delete_object(request,subject)
    return redirect('subjects')

def delete_lecture(request, id):
    lecture = get_object_or_404(Lecture, id=id)

    subject = lecture.subject
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if subject.private and user != subject.user:
        return forbidden_request()
    
    delete_object(request,lecture)
    return redirect('subject', id=lecture.subject.id)

def delete_question(request, id):
    question = get_object_or_404(Question, id=id)

    subject = question.lecture.subject
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if subject.private and user != subject.user:
        return forbidden_request()
    
    delete_object(request, question)
    return redirect('lecture', id=question.lecture.id)

def delete_test(request, id):
    test = get_object_or_404(Test, id=id)

    subject = test.question.lecture.subject
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if subject.private and user != subject.user:
        return forbidden_request()
    
    delete_object(request, test)
    return redirect('question', test.question.id)

def delete_quizz(request, id):
    quizz = get_object_or_404(Quizz, id=id)

    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if user != quizz.user:
        return forbidden_request()
    
    delete_object(request, quizz)
    return redirect('quizzes')

def import_excel(request):
    user = request.user
    task_id = None
    if request.method == 'POST':
        form = ImportExcelForm(request.POST, request.FILES)
        if form.is_valid():
            excel_file = request.FILES['file_path']
            name = request.POST.get('name')
            short_name = request.POST.get('short_name')
            existing_subject =  Subject.objects.filter(short_name=short_name).first()
            if existing_subject:
                if existing_subject.user != user:
                    messages.error(request, f"This short name is already used by someone else. Please choose another one")
                    return render(request,'quizz/import_excel.html', {'form': form})
            file_content = excel_file.read()
            file_name = excel_file.name
            if file_name.endswith(".xlsx"):
                engine = "openpyxl"
            elif file_name.endswith(".xls"):
                engine = "xlrd"
            else:
                raise ValueError("Format Excel non supporté")
            encoded_file_content = base64.b64encode(file_content).decode('utf-8')
            task = ImportTask.objects.create(user=user)
            task_id=task.id
            print(task.id)
            import_task(name,short_name,user.id,encoded_file_content,task.id, engine)
            print("hello !!")
    else:
        form = ImportExcelForm()
    title = _("Import subject")
    meta_description = _("Import a subject from an Excel file into Brilliant Wings. Easily upload your learning materials and start quizzing yourself today!")
    return render(request,'quizz/import_excel.html', {'form': form, 'task_id': task_id, 'title': title, 'meta_description': meta_description})

def check_import_task(request, task_id):
    task = ImportTask.objects.get(pk=task_id)
    print(task.progress)
    return JsonResponse({'progress': task.progress, 'status': task.status})

def game(request, id):
    user = request.user
    if not user.is_authenticated :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    quizz = get_object_or_404(Quizz, pk=id)
    
    #if user.is_anonymous:
    #    return redirect('login')
    if quizz.user and user != quizz.user:
        return forbidden_request()
    if user.is_anonymous and visitor_id != quizz.visitor_id:
        print(visitor_id, quizz.visitor_id)
        return forbidden_request()
    if not quizz.new_question_date:
        quizz.new_question_date = timezone.now()
        quizz.save()
    

    is_correct = None
    # Vérifier s'il y a des questions restantes
    if quizz.questions.exists():
        if not quizz.current_question:
            quizz.current_question = random.choice(quizz.questions.all())
    else:
        return redirect('game_end', id=id)
    
    mode = quizz.mode.name
        
    #Si on clique sur soumettre
    if request.method == 'POST' and request.POST.get('action') == 'attempt':
        print(quizz.current_question)
        quizz.new_question_date = timezone.now()
        quizz.save()
        quizz.answers_count+=1
        full_answer = request.POST.get('answer')
        user_answer = simplify(full_answer)
        correct_answer = simplify(quizz.current_question.answer)
        is_correct = False

        #si le temps n'a été écoulé
        if not quizz.timeout():
            is_correct = user_answer == correct_answer
            if not is_correct and quizz.sim_answers and len(quizz.current_question.suggestions)==0:
                jaccard_sim = jaccard_chars(user_answer,correct_answer)
                if jaccard_sim >= 0.8:
                    is_correct = True
            #Vérification par IA
            #if not is_correct and quizz.sim_answers and not user.is_anonymous and UserSettings.objects.get(user=user).premium:
            #    openai_prompt = f"The question is: '{quizz.current_question.question}.\nThe given answer is '{quizz.current_question.answer}'.\nIs the following question also valid ?\n{request.POST.get('answer')}\n\nAnswer yes or no"
            #    chat_completion = client.chat.completions.create(
            #    messages=[{"role": "user","content": openai_prompt,}],
            #    model="gpt-3.5-turbo",
            #)
            #    generated_text = chat_completion.choices[0].message.content
            #    print(generated_text)
            #    if simplify(generated_text[0]) == 'y':
            #        is_correct = True
        #Réinitialiser l'ID de la tâche
        quizz.save()

        Test.objects.create(
            date=timezone.now(),
            correct=is_correct,
            question=quizz.current_question,
            hints=quizz.hints,
            expected_answer = quizz.current_question.answer,
            given_answer = request.POST.get('answer'),
            sim_answers = quizz.sim_answers,
            timer = quizz.timer,
            user = user if user.is_authenticated else None,
            visitor_id = visitor_id if user.is_anonymous else None
        ).save()

        if quizz.timeout():
            messages.error(request, _(f"Too late! It was") + f" : {quizz.current_question.answer}")
        elif is_correct:
            quizz.correct_answers_count+=1
            messages.success(request, f"{quizz.current_question.answer} " + _("is a good answer!"))
        else:
            messages.error(request, f"{full_answer} "+ _("is a wrong answer, it was") + f": {quizz.current_question.answer}")
            if mode == "Error-free":
                quizz.questions.clear()

        quizz.save()

        if mode == "Normal" or is_correct:
            quizz.questions.remove(quizz.current_question)
            quizz.current_question = None
            
        if quizz.questions.exists():
            if not quizz.current_question:
                quizz.current_question = random.choice(quizz.questions.all())
        else:
            return redirect('game_end', id=id)
    quizz.save()    
    if request.method == 'POST' and request.POST.get('action') == 'edit' and quizz.current_question:
        return redirect('question',id=quizz.current_question.id)
    
    #S'il n'y a pas de timer, lancer un timer
    #if quizz.timer.name in ['30s', '60s']:
    #    if quizz.timeout():
    #        quizz.save()
    #        print('Temps écoulé')
    #        raise Exception(_("Time is up!"))  # Lever une exception pour marquer l'échec


    score = get_score(quizz)
    suggestions = None
    hint = None
    if quizz.hints:
        if quizz.current_question.suggestions:
            suggestions = quizz.current_question.suggestions
            suggestions.append(quizz.current_question.answer)
            random.shuffle(suggestions)
        else:
            hint = hide(quizz.current_question.answer)
    
    #Popup images
    popup_image = None
    if is_correct == True or is_correct == False:
        #Choose a random positive image from the subject if at least one exists
        popup_images = SubjectImage.objects.filter(subject=quizz.current_question.lecture.subject, is_positive=is_correct)
        if popup_images.count()>0:
            popup_image = random.choice(popup_images)

    return render(request, 'quizz/game.html', {
        'quizz': quizz,
        'count': quizz.questions.count(),
        'question': quizz.current_question,
        'hint': hint,
        'score':score*100,
        'suggestions': suggestions,
        'allow_edit': quizz.current_question.user == user,
        'display_subject': quizz.topic_type not in ['subject','lecture','question'],
        'display_lecture':quizz.topic_type not in ['lecture','question'],
        'victory' :is_correct==True,
        'defeat': is_correct==False,
        'title' : _('Quiz Game'),
        'popup_image':popup_image
    })

def check_quizz_timeout(request, quiz_id):
    print('check_quizz_timeout')
    try:
        quizz = Quizz.objects.get(pk=quiz_id)
        if quizz.timer.name in ['30s', '60s']:
            print(quizz.timeleft(),quizz.timeout())
            response_data = {
                'chron':True,
                'timeleft':quizz.timeleft(),
                'duration':30.0 if quizz.timer.name=='30s' else 60.0,
                'timeout':quizz.timeout()  # Récupère l'état actuel du timeout
            }
        else:
            response_data = {'chron':False}
    except Quizz.DoesNotExist:
        response_data = {
            'chron': False
        }
    return JsonResponse(response_data)

def game_end(request, id):
    
    user = request.user
    if not user.is_authenticated :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    quizz = get_object_or_404(Quizz, pk=id)
    score = get_score(quizz)
    #quizz_type, topic_id, complete = quizz.descr.split("_")
    level = get_level(score,quizz.mode.name)
    oldTrophies = []
    is_lecture = False
    complete = quizz.complete
    included_trophies = []
    excluded_trophies = []
    
    if quizz.topic_type == "subject":
        if user.is_authenticated:
            oldTrophies = SubjectTrophy.objects.filter(mode__user=user,subject__id=quizz.topic_id)
        else:
            oldTrophies = SubjectTrophy.objects.filter(mode__visitor_id=visitor_id,subject__id=quizz.topic_id)
    elif quizz.topic_type == "lecture":
        if user.is_authenticated:
            oldTrophies = LectureTrophy.objects.filter(mode__user=user,lecture__id=quizz.topic_id)
        else:
            oldTrophies = LectureTrophy.objects.filter(mode__visitor_id=visitor_id,lecture__id=quizz.topic_id)
        is_lecture = True
    trophyCollection = []
    for trophy in oldTrophies:
        trophyCollection.append(dict_trophy(trophy))
    newTrophy = None
    
    if quizz.topic_type in ["subject","lecture"] and level and complete:
        print(quizz.timer,True if int(complete)-1 else False,level,(True if quizz.topic_type=="lecture" else False))
        animal = Animal.objects.filter(timer=quizz.timer,complete=(True if int(complete)-1 else False),level=level,is_lecture=(True if quizz.topic_type=="lecture" else False))[0]
        if user.is_authenticated:
            trophyMode = TrophyMode.objects.create(sim_answers=quizz.sim_answers,hints=quizz.hints,user=user,animal=animal)
        else:
            trophyMode = TrophyMode.objects.create(sim_answers=quizz.sim_answers,hints=quizz.hints,visitor_id=visitor_id,animal=animal)
        if quizz.topic_type == "subject":
            subject = get_object_or_404(Subject, pk=quizz.topic_id)
            if quizz.creation_date < subject.last_change_date:
                trophyMode.current = False
                trophyMode.save()
            newTrophy = SubjectTrophy.objects.create(mode=trophyMode,subject=subject)
            included_trophies, excluded_trophies = get_included_trophies(newTrophy,is_lecture)
            newTrophy = dict_trophy(newTrophy)
        elif quizz.topic_type == "lecture":
            lecture = get_object_or_404(Lecture, pk=quizz.topic_id)
            if quizz.creation_date < lecture.last_change_date:
                trophyMode.current = False
                trophyMode.save()
            newTrophy = LectureTrophy.objects.create(mode=trophyMode,lecture=lecture)
            included_trophies, excluded_trophies = get_included_trophies(newTrophy,is_lecture)
            newTrophy = dict_trophy(newTrophy)
    

    #Comparaison avec les trophées précédents
    if newTrophy and trophyCollection:
        t1 = newTrophy["trophy"]
        trophies_to_delete = []
        for trophy in trophyCollection:
            t2 = trophy["trophy"]
            if str(t1) == str(t2):
                t1.mode.delete()
                t1.delete()
                newTrophy = None
                break
            elif trophy_superiority(t1,t2):
                trophies_to_delete.append(trophy)
            elif trophy_superiority(t2,t1):
                t1.mode.delete()
                t1.delete()
                newTrophy = None
                break
        for trophy in trophies_to_delete:
            t2 = trophy["trophy"]
            trophyCollection.remove(trophy)
            t2.mode.delete()
            t2.delete()

    renewed_trophy = None
    complete_trophy = None
    levelup_trophy = None
    timerup_trophy = None
    no_sim_trophy = None
    no_hint_trophy = None
    complete = 1 if int(complete)-1 else 0
    sim_answers = quizz.sim_answers
    hints = quizz.hints
    timer_level = quizz.timer.level
    mode_level = quizz.mode.level
    best_trophy=False
    if complete and (not hints) and (not sim_answers) and timer_level==2 and mode_level==2 and level==7:
        best_trophy=True
    if newTrophy:
        print(newTrophy["trophy"], complete,level,quizz.timer,is_lecture,sim_answers,hints)
        renewed_trophy, complete_trophy, levelup_trophy, timerup_trophy, no_sim_trophy, no_hint_trophy = get_upgraded_trophies(newTrophy["trophy"], complete,level,quizz.timer,is_lecture,sim_answers,hints)
    #quizz.delete()
    
    return render(request, 'quizz/game_end.html', {'score':score*100,
                                                   'trophy':newTrophy,
                                                   'trophy_collection':trophyCollection,
                                                   'complete_trophy':complete_trophy,
                                                   'levelup_trophy':levelup_trophy,
                                                   'timerup_trophy':timerup_trophy,
                                                   'no_sim_trophy':no_sim_trophy,
                                                   'no_hint_trophy':no_hint_trophy,
                                                   'renewed_trophy':renewed_trophy,
                                                   'action':quizz.topic_type,
                                                     'topic_id':quizz.topic_id,
                                                     'sim_answers':1 if sim_answers else 0,
                                                     'hints':1 if hints else 0,
                                                     'timer_level':timer_level,
                                                     'mode_level':mode_level,
                                                     'complete':complete,
                                                     'level':level,
                                                     'best_trophy':best_trophy,
                                                    'anonymous':user.is_anonymous,
                                                    'trophies_included':included_trophies,
                                                    'trophies_excluded':excluded_trophies,})

def game_start(request,quizz_type,id=0,sim_answers=1,hints=1,timer=0,mode=0,complete=0):
    quizz_title = 'error'
    user = request.user
    if not user.is_authenticated :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    #if user.is_anonymous and not request.session.session_key:
    #    return redirect('login')
    
    trophies = None
    expected_trophies=None
    mode=QuizzMode.objects.get(level=mode)
    timer=TimerMode.objects.get(level=timer)
    sim_answers=False if sim_answers==0 else 1
    hints=False if hints==0 else 1
    total_size =0
    topic_id = None
    if quizz_type == 'subjects' :
        quizz_title = _('Tout')
        total_size = Question.objects.filter(lecture__subject__user=user).count()
    elif quizz_type == 'subject' :
        selected_subject = get_object_or_404(Subject,pk=id)
        topic_id=selected_subject.id
        if selected_subject.private and user != selected_subject.user :
            return forbidden_request()
        quizz_title = selected_subject.name
        total_size = Question.objects.filter(lecture__subject=selected_subject).count()
        trophies_found = SubjectTrophy.objects.filter(mode__user=user,subject__id=id)
        if trophies_found.count():
            trophies = (dict_trophy(trophy) for trophy in trophies_found)
    elif quizz_type == 'lecture' :
        selected_lecture = get_object_or_404(Lecture,pk=id)
        topic_id=selected_lecture.id
        if selected_lecture.subject.private and user != selected_lecture.subject.user:
            return forbidden_request()
        quizz_title = selected_lecture.name
        total_size = Question.objects.filter(lecture=selected_lecture).count()
        if user.is_authenticated:
            trophies_found = LectureTrophy.objects.filter(mode__user=user,lecture__id=id)
        else:
            trophies_found = LectureTrophy.objects.filter(mode__visitor_id=request.session.session_key,lecture__id=id)
        if trophies_found.count():
            trophies = (dict_trophy(trophy) for trophy in trophies_found)
    elif quizz_type == 'question' :
        selected_question = get_object_or_404(Question,pk=id)
        if selected_question.lecture.subject.private and user != selected_question.lecture.subject.user:
            return forbidden_request()
        quizz_title = selected_question.question
        total_size = 1
    else :
        return forbidden_request()
    quizz_size = total_size
    if total_size>15 and not complete:
        quizz_size = 15
    if quizz_type in ['subject','lecture']:
        expected_trophies = get_expected_trophies(mode,quizz_type,topic_id,quizz_size,total_size,timer,sim_answers,hints)
    if request.method == 'POST':
        form = CreateQuizzForm(request.POST)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            quizz_name = cleaned_data['quizz_name']
            selected_mode = cleaned_data['mode']
            hints = cleaned_data['hints']
            max_questions = cleaned_data['max_questions']
            selected_timer = cleaned_data['timer']
            sim_answers=cleaned_data['sim_answers']
            trophies = None
            if quizz_type == 'subjects' :
                questions = Question.objects.all().order_by('?')[:max_questions]
            elif quizz_type == 'subject' :
                questions = Question.objects.filter(lecture__subject=selected_subject).order_by('?')[:max_questions]
            elif quizz_type == 'lecture' :
                questions = Question.objects.filter(lecture=selected_lecture).order_by('?')[:max_questions]
            elif quizz_type == 'question':
                questions = Question.objects.filter(id=selected_question.id)
            

            # Créer le quizz sans les questions
            complete = 0
            if max_questions>=total_size:
                complete=2
            elif max_questions>=15:
                complete=1
            if user.is_authenticated:
                quizz = Quizz.objects.create(name=quizz_name, mode=selected_mode, hints=hints, user=user, creation_date = timezone.now(), timer=selected_timer,sim_answers=sim_answers, topic_type=quizz_type,topic_id=id,complete=complete)#descr=f"{quizz_type}_{id}_{complete}")
            else:
                quizz = Quizz.objects.create(name=quizz_name, mode=selected_mode, hints=hints, visitor_id=visitor_id, creation_date = timezone.now(), timer=selected_timer,sim_answers=sim_answers, topic_type=quizz_type,topic_id=id,complete=complete)#descr=f"{quizz_type}_{id}_{complete}")
            
            
            # Associer les questions au quizz
            quizz.questions.set(questions)
            quizz.initial_questions_count = quizz.questions.count()
            quizz.save()
            messages.success(request, _("The quizz") + f" {quizz.name} " + _("has been successfully created"))
            if request.POST.get('action') == 'save_and_play':
                return redirect('game',id=quizz.id)

    initial_data = {'quizz_name': quizz_title,'max_questions':quizz_size,'mode':mode,'timer':timer, 'sim_answers':sim_answers,'hints':hints}
    form = CreateQuizzForm(initial=initial_data,max_questions_available=total_size)
    
    return render(request, 'quizz/game_start.html',{'form':form, 'quizz_type':quizz_type, 'topic_id':topic_id, 'quizz_title': quizz_title, 'trophies':trophies, 'object_type':quizz_type, 'total_size':total_size, 'expected_trophies': expected_trophies})

def quick_start(request, id):
    lecture = get_object_or_404(Lecture, pk=id)
    if lecture.subject.private and request.user != lecture.subject.user:
        return forbidden_request()
    #if lecture.subject.short_name not in demosubjects:
    #    return forbidden_request()
    user = request.user
    visitor_id = None
    if not user.is_authenticated :
        user=None
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    selected_mode = QuizzMode.objects.get(level=0)
    selected_timer = TimerMode.objects.get(level=0)
    quizz = Quizz.objects.create(name=lecture.name, mode=selected_mode, hints=True, user=user, visitor_id=visitor_id,creation_date = timezone.now(), timer=selected_timer,sim_answers=True, topic_type='lecture',topic_id=id,complete=1)#descr=f"lecture_{id}_{1}")
    questions = Question.objects.filter(lecture__id=id).order_by('?')
    questions = questions[:min(15,len(questions))]
    quizz.questions.set(questions)
    quizz.initial_questions_count = quizz.questions.count()
    quizz.save()
    return redirect('game',id=quizz.id)

def random_start(request):
    language = Language.objects.filter(code=request.LANGUAGE_CODE).first()
    random_lecture = random.choice(Lecture.objects.filter(subject__language = language,subject__private = False))
    return game_start(request,'lecture',random_lecture.id)

def quizzes(request):
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    filterForm = QuizzFilterForm(request.GET)
    quizzes = Quizz.objects.filter(user=user,questions__isnull=False).distinct()
    if filterForm.is_valid():
        quizzes = filterForm.filter_queryset(quizzes)
    quizzes = paginate_queryset(quizzes.order_by(f"{'-' if request.GET.get('order', 'asc') == 'desc' else ''}{request.GET.get('sort_by', 'name')}"), request, getChildrenPerPage(request))
    fields = {'name':_('Name'),'mode':_('Mode'),'timer':'Timer'}
    title = _("Current games")
    meta_description = _("Manage and track your ongoing quizzes with ease. View your current games, monitor progress, and continue your learning journey seamlessly.")
    context = prepare_render_context('quizzes', filterForm, quizzes, request, fields, childurl='quizz', gameurl=None, property=False,title=title, meta_description=meta_description)
    context['current_games']=True
    return render(request, 'quizz/quizzes.html', context)

def quizz(request,id):
    quizz = get_object_or_404(Quizz, pk=id)
#    try:
#        quizz_type, topic_id, complete = quizz.descr.split("_")
#        
#    except:
#        quizz.delete()
#        messages.error(request, f"The quizz has been deleted since no information about if has been found")
#        return quizzes(request)
    quizz_type = quizz.topic_type
    topic_id = quizz.topic_id
    complete = quizz.complete
    expected_trophies = None
    if quizz_type in ["lecture",'subject']:
        total_size = 0
        damaged = False
        if quizz_type=="subject":
            try:
                total_size = Question.objects.filter(lecture__subject__id=topic_id).count()
                damaged = (quizz.creation_date<Subject.objects.get(pk=topic_id).last_change_date)
            except Subject.DoesNotExist:
                quizz.delete()
                messages.error(request, f"The quizz has been deleted since the subject it is about has been deleted")
                return quizzes(request)
        elif quizz_type=="lecture":
            try:
                total_size = Question.objects.filter(lecture__id=topic_id).count()
                damaged = (quizz.creation_date<Lecture.objects.get(pk=topic_id).last_change_date)
            except Lecture.DoesNotExist:
                quizz.delete()
                messages.error(request, f"The quizz has been deleted since the lecture it is about has been deleted")
                return quizzes(request)
        expected_trophies = get_expected_trophies(quizz.mode,quizz_type,topic_id,quizz.initial_questions_count,total_size,quizz.timer,quizz.sim_answers,quizz.hints,damaged)
        
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if user != quizz.user:
        return forbidden_request()
    updateForm = QuizzUpdateForm(instance=quizz)
    if request.method == 'POST':
        if request.POST['action'] == 'update':
            updateForm = QuizzUpdateForm(request.POST, instance=quizz)
            if updateForm.is_valid():
                cleaned_data = updateForm.cleaned_data
                quizz.name = cleaned_data['name']
                quizz.mode = cleaned_data['mode']
                quizz.save()
                message_modification(request,quizz.name)
    info = {_('Name'):quizz.name,
            _('Remaining questions'):quizz.questions.count(),
            _('Mode'):quizz.mode.name,
            _('Timer mode'):quizz.timer.name,
            _('Hints'):quizz.hints,
            _('Similar answers'):quizz.sim_answers,
            _('Creation date'):quizz.creation_date,
            _('Last update'):quizz.last_change_date
            }
    
    context = prepare_render_context(None, request=request, object=quizz, deleteurl='delete_quizz', updateForm=updateForm, parenturl='quizzes', gameurl='game', quizz=True, info=info)
    context["expected_trophies"]=expected_trophies
    return render(request, 'quizz/quizz.html', context)

def register(request):
    user = request.user
    if not user.is_authenticated :
        if not request.session.session_key:
            request.session.create()
        visitor_id = request.session.session_key
    if not user.is_anonymous:
        logout(request)
    if request.method == 'POST':
        print('POST register')
        form = UserCreationForm(request.POST)
        if form.is_valid():
            print('form valid')
            user = form.save()
            login(request, user)
            
            #if user.is_anonymous:
            trophies = LectureTrophy.objects.filter(mode__visitor_id=visitor_id)
            for trophy in trophies:
                trophy.mode.user = user
                trophy.mode.visitor_id = None
                trophy.mode.save()

            liked_lectures = Lecture.objects.filter(visitor_likes__contains=[visitor_id])
            discarded_lectures = Lecture.objects.filter(visitor_discards__contains=[visitor_id])
            for lecture in liked_lectures:
                lecture.user_likes.add(user)
                lecture.visitor_likes.remove(visitor_id)
                lecture.save()
            for lecture in discarded_lectures:
                lecture.user_discards.add(user)
                lecture.visitor_likes.remove(visitor_id)
                lecture.save()
            messages.success(request, _("Welcome")+ f", {user.username}")
            return redirect('subjects')  # Redirige vers le tableau de bord après inscription
        else:
            print('form invalid')
            messages.error(request,_("The registration form was not filled correctly"))
    else:
        form = UserCreationForm()
    title = _("Register")
    meta_description = _("Join Brilliant Wings today and unlock a world of knowledge! Register now to create your personalized account and start your learning journey with our engaging quizzes and educational resources.")
    return render(request, 'quizz/register.html', {'form': form, 'title': title, 'meta_description': meta_description})

def user_login(request):
    visitor_id = request.session.session_key
    if not request.user.is_anonymous:
        logout(request)
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                if visitor_id:
                    trophies = LectureTrophy.objects.filter(mode__visitor_id=visitor_id)
                    user_trophies = LectureTrophy.objects.filter(mode__user=user)
                    for trophy in trophies:
                        for user_trophy in user_trophies:
                            if trophy_superiority(user_trophy,trophy):
                                trophy.mode.delete()
                                trophy.delete()
                                break
                            elif trophy_superiority(trophy,user_trophy):
                                trophy.mode.delete()
                                trophy.delete()
                        trophy.mode.user = user
                        trophy.mode.visitor_id = None
                        trophy.mode.save()
                                

                return redirect('subjects')  # Redirige vers le tableau de bord après connexion
    else:
        form = AuthenticationForm()
    title = _("Login")
    meta_description = _("Access your Brilliant Wings account and continue your learning journey. Log in now to create subjets, lectures and quizzes, track your progress and gain new trophies.")
    return render(request, 'quizz/login.html', {'form': form,"title":title,"meta_description":meta_description})

def user_logout(request):
    logout(request)
    return redirect('login')  # Redirige vers la page de connexion après déconnexion

def user_account(request):
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'logout':
            logout(request)
            messages.success(request, _("You have been logged out."))
            return redirect('login')  # Redirige vers la page de connexion après déconnexion
        
        elif action == 'delete':
            user.delete()  # Supprime le compte utilisateur
            messages.success(request, _("Your account has been successfully removed."))
            return redirect('register')  # Redirige vers la page d'inscription après suppression du compte
    
    filterForm = TrophyFilterForm(request.GET)

    
    subjectTrophies = SubjectTrophy.objects.filter(mode__user=user)
    lectureTrophies = LectureTrophy.objects.filter(mode__user=user)
    if filterForm.is_valid():

        subjectTrophies = filterForm.filter_queryset(subjectTrophies) 
        lectureTrophies = filterForm.filter_queryset(lectureTrophies) 
    subjects_with_trophies=[]

    #Ajout des trophées de matière
    for subjectTrophy in subjectTrophies:
        subject = subjectTrophy.subject
        subjectTrophy = dict_trophy(subjectTrophy)
        for obj in subjects_with_trophies:
            if obj["subject"] == subject:
                obj["trophies"].append((subjectTrophy))
                break
        else:
            subjects_with_trophies.append({"subject": subject, "trophies": [subjectTrophy],"lectures":[]})

    #Ajout des trophées de cours
    for lectureTrophy in lectureTrophies:
        lecture = lectureTrophy.lecture
        subject = lecture.subject
        lectureTrophy = dict_trophy(lectureTrophy)
        for obj in subjects_with_trophies:
            
            #Cas 1 : la matière existe déjà
            if obj["subject"] == subject:
                for obj2 in obj["lectures"]:
                    if obj2["lecture"] == lecture:
                        obj2["trophies"].append(lectureTrophy)
                        break
                else:
                    obj["lectures"].append({"lecture":lecture,"trophies":[lectureTrophy]})
                break

            #Cas 2 la matière n'existe pas
        else:
            subjects_with_trophies.append({"subject":subject,"trophies":[],"lectures":[{"lecture":lecture,"trophies":[lectureTrophy]}]})
                
    fields = {'description':_('Description'),'trophies':_('Trophy'),'origin':_('Origin')}

    children = []
    for trophy in subjectTrophies:
        child = {'trophies':[dict_trophy(trophy)],
                 'topic_type':'subject',
                 'trophy_id':trophy.id,
                 'as_dict':{'name': trophy.description,
                            'trophies':'',
                            'topic':trophy.origin}
                 }
        children.append(child)
                 
    for trophy in lectureTrophies:
        child = {'trophies':[dict_trophy(trophy)],
                 'topic_type':'lecture',
                 'trophy_id':trophy.id,
                 'as_dict':{'name': trophy.description,
                            'trophies':'',
                            'topic':trophy.origin}
                 }
        children.append(child)
    
    paginated = paginate_queryset(children, request, getChildrenPerPage(request))
    for pagin in paginated:
        print(pagin)
    
    user_settings, created = UserSettings.objects.get_or_create(user=user)
    context={'info':{_('Username'):user.username,
                     _('Amount of subjects'):Subject.objects.filter(user=user).count(),
                     _('Amount of lectures'):Lecture.objects.filter(user=user).count(),
                     _('Amount of questions'):Question.objects.filter(user=user).count(),
                     _('Amount of attempts'):Test.objects.filter(user=user).count(),
                     _('Amount of successful attempts'):Test.objects.filter(user=user, correct=True).count(),
                     _('Money spent'):f"{round(user_settings.money_spent,4)} $"},
              'trophies':subjects_with_trophies,
              'account':True,
              'fields':fields,
              'children':paginated,
              'urls':{'action':'account'},
              'amounts_of_children': AVAILABLE_CHILDREN_PER_PAGE,
              'children_per_page': getChildrenPerPage(request),
              'forms':{'filter':filterForm},
              'title':_("My account"),
              'meta_description':_("Manage your Brilliant Wings account, track your learning progress, and view your earned trophies. Access your personalized dashboard to enhance your educational experience.")
}
    
    return render(request, 'quizz/account.html',context)

def download_excel(request, id):
    # Récupérer le sujet correspondant
    subject = Subject.objects.get(id=id)
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if user != subject.user:
        return forbidden_request()
    # Créer un objet Excel
    output = BytesIO()
    #writer = pd.ExcelWriter(output, engine='openpyxl')

#    with pd.ExcelWriter(output, engine='openpyxl') as writer:
#        lectures = Lecture.objects.filter(subject=subject)
#        for lecture in lectures:
#            questions = Question.objects.filter(lecture=lecture)
#            data = {
#                'Question': [q.question for q in questions],
#                'Answer': [q.answer for q in questions]
#            }
#            df = pd.DataFrame(data)
#            df.to_excel(writer, sheet_name=lecture.name[:31], index=False, header=False)  # max 31 caractères pour les noms de feuilles Excel

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        lectures = Lecture.objects.filter(subject=subject)

        for lecture in lectures:
            questions = Question.objects.filter(lecture=lecture)

            rows = []
            max_suggestions = 0
            max_sources = 0

            # 🔍 On mesure combien de colonnes il faudra
            for q in questions:
                max_suggestions = max(max_suggestions, len(q.suggestions or []))
                max_sources = max(max_sources, len(q.sources or []))

            # 🧱 Construction des lignes
            for q in questions:
                suggestions = q.suggestions or []
                sources = q.sources or []

                # padding pour que toutes les lignes aient la même longueur
                suggestions += [""] * (max_suggestions - len(suggestions))
                sources += [""] * (max_sources - len(sources))

                # préfixe src:
                sources = [f"src:{s}" if s else "" for s in sources]

                row = [q.question, q.answer] + suggestions + sources
                rows.append(row)

            # 🏷️ Optionnel : headers propres
            columns = (
                ["Question", "Answer"] +
                [f"Suggestion {i+1}" for i in range(max_suggestions)] +
                [f"Source {i+1}" for i in range(max_sources)]
            )

            df = pd.DataFrame(rows, columns=columns)

            df.to_excel(
                writer,
                sheet_name=clean_sheet_name(lecture.name),
                index=False,
                header=False
            )


    output.seek(0)

    # Configurer la réponse HTTP pour le téléchargement
    response = HttpResponse(output, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename={subject.short_name}.xlsx'

    return response

def generate_questions(request, lecture_id):
    lecture = get_object_or_404(Lecture, pk=lecture_id)
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    if user != lecture.subject.user:
        return forbidden_request()
    user_settings, created = UserSettings.objects.get_or_create(user=user)
    if not user_settings.premium:
        return premium_offer(request)
    default_prompt = f"{lecture.subject.name} - {lecture.name}."
    form = QuestionGenerationForm(initial={'prompt': default_prompt})
    return render(request, 'quizz/generate_questions.html', {'form': form, 'lecture': lecture})

    
@login_required
@csrf_exempt
def generate(request,lecture_id):
    lect = get_object_or_404(Lecture, pk=lecture_id)
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    user_settings, created = UserSettings.objects.get_or_create(user=user)
    if user != lect.subject.user or not user_settings.premium:
        return forbidden_request()
    if request.method == 'POST':
        form = QuestionGenerationForm(request.POST) 
        if form.is_valid():
            num_questions = form.cleaned_data['num_questions']
            #difficulty = form.cleaned_data['difficulty']
            prompt = form.cleaned_data['prompt']
            #size_answers = form.cleaned_data['size_answers']
            using_content = form.cleaned_data['using_content']
            if using_content:
                content = f"\n{lect.content}"
            else:
                content = f"\n{prompt}"
            # Appel à l'API OpenAI pour générer des questions
            questions_and_answers = []
            chunks = chunk_text(content)
            system_prompt = "\n".join([
                _2("Tu es un générateur de questions pédagogiques en français."),
                _2("Tu produis uniquement le résultat demandé, sans explication."),
                _2("Les réponses doivent être extrêmement courtes (un mot ou un nombre si possible)."),
                _2("Les questions doivent être détaillées et pouvoir se comprendre sans avoir accès au texte source.")])

            for chunk in chunks:

                user_prompt = "\n".join([
                _2("Génère ") + str((num_questions) * 4000 // len(chunk)+1) + _("questions-réponses."),
                "",
                _2("Contraintes :"),
                _2("- Questions variées"),
                _2("- Réponses très courtes"),
                _2("- Format EXACT :"),
                "",
                "Q: ...",
                "A: "+_2("bonne_reponse;faux1;faux2;faux3"),
                "",
                _2("La première réponse est la correcte."),
                _2("Les autres sont plausibles mais fausses."),
                _2("Ne jamais générer dans les questions 'selon/d'après le texte'"),
                "",
                _2("Theme :"),
                f"{lect.subject.name} - {lect.name}",
                "",
                _2("Texte source :"),
                "\"\"\"",
                chunk,
                "\"\"\""])
                chat_completion = client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    model="gpt-4.1-nano-2025-04-14",
                    temperature=0.7,
                    presence_penalty=0.3
                )

                # Traitement de la réponse de l'API pour obtenir les questions
                usage = chat_completion.usage
                user_settings.money_spent += usage.prompt_tokens * 0.2 / 1000000 + usage.completion_tokens * 0.8 / 1000000
                user_settings.save()
                generated_text = chat_completion.choices[0].message.content
                #print(generated_text)
                questions_and_answers += parse_questions(generated_text)
                #print(questions_and_answers)

            return render(request, 'quizz/generated_questions.html', {
                'form': form,
                'questions': questions_and_answers,
                'lecture': lecture
            })
    return render(request, 'quizz/error.html')

def generate_content(request,lecture_id):
    
    lect = get_object_or_404(Lecture, pk=lecture_id)
    user = request.user
    if user.is_anonymous:
        return redirect('login')
    user_settings, created = UserSettings.objects.get_or_create(user=user)
    if user != lect.subject.user:
        return JsonResponse({'status': 'error', 'message': 'This is not your lecture!'}, status=500)
    if not user_settings.premium:
        return JsonResponse({'status': 'error', 'message': 'You are not premium!'}, status=500)
    try:
        print("hello")
        openai_prompt = _("Génère un cours de 1000 caractères maximum sur ") + f"{lect.subject.name} : {lect.name}"
        chat_completion = client.chat.completions.create(
                    messages=[
                        {
                            "role": "user",
                            "content": openai_prompt,
                        }
                    ],
                    model="gpt-3.5-turbo",
                )

        # Traitement de la réponse de l'API pour obtenir les questions
        usage = chat_completion.usage
        user_settings.money_spent += usage.prompt_tokens * 0.2 / 1000000 + usage.completion_tokens * 0.8 / 1000000
        user_settings.save()
        generated_text = chat_completion.choices[0].message.content
        print(generated_text)
        lect.content = generated_text
        lect.save()
        # Renvoie de la réponse sous forme de JSON
        return JsonResponse({'status': 'success', 'content': generated_text})

    except Exception as e:
        # En cas d'erreur, renvoie une réponse d'erreur
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

@login_required
@csrf_exempt
def add_question(request):
    user = request.user
    if user.is_anonymous:
            return redirect('login')
    if request.method == 'POST':
        question_text = request.POST.get('question')
        answer_text = request.POST.get('answer')
        suggestions_text = request.POST.get('suggestions')
        suggestions = []
        for s in suggestions_text.split('\n'):
            if len(s.strip())>0:
                suggestions.append(s.strip())
        lecture_id = request.POST.get('lecture_id')
        
        try:
            lecture = Lecture.objects.get(id=lecture_id)
            if user != lecture.subject.user:
                return forbidden_request()
            question = Question.objects.create(
                question=question_text,
                answer=answer_text,
                suggestions=suggestions,
                lecture=lecture,
                user=request.user,
                creation_date = timezone.now()
            ).save()
            return JsonResponse({'status': 'success', 'message': 'Question added', 'question_id': question.id})
        except Lecture.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Lecture not found'}, status=404)

    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)


@login_required
@csrf_exempt
def add_all_questions(request):
    user = request.user
    if user.is_anonymous:
            return redirect('login')
    if request.method == 'POST':
        questions = request.POST.getlist('questions[]')
        lecture_id = request.POST.get('lecture_id')
        print(questions)

        try:
            lecture = Lecture.objects.get(id=lecture_id)
            if user != lecture.subject.user:
                return forbidden_request()
            for question_data in questions:
                question_text, answer_text = question_data.split('||')
                Question.objects.create(
                    question=question_text,
                    answer=answer_text,
                    lecture=lecture,
                    user=request.user,
                     creation_date = timezone.now()
                ).save()

            return JsonResponse({'status': 'success', 'message': 'All questions added'})
        except Lecture.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Lecture not found'}, status=404)

    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)



def settings(request):
    user = request.user
    if user.is_anonymous:
            return redirect('login')
    user_settings, created = UserSettings.objects.get_or_create(user=user)

    if request.method == 'POST':
        form = UserSettingsForm(request.POST, instance=user_settings)
        if form.is_valid():
            form.save()
            return redirect('settings')
    else:
        form = UserSettingsForm(instance=user_settings)

    context = {
        'form': form
    }
    return render(request, 'quizz/settings.html', context)

@csrf_exempt
def update_expected_trophies(request):
    if request.method == "POST":
        try:
            # Récupération des données du formulaire
            max_questions = int(request.POST.get('max_questions', 1))
            mode_id = request.POST.get('mode')
            hints = request.POST.get('hints') in ['1','on']
            sim_answers = request.POST.get('sim_answers') in ['1','on']
            timer_id = request.POST.get('timer')
            object_type = request.POST.get('object_type')
            topic_id = request.POST.get('topic_id')
            total_size = int(request.POST.get('total_size'))
            mode = QuizzMode.objects.get(id=mode_id)
            timer = TimerMode.objects.get(id=timer_id)
            
            html = ""
            for trophy in get_expected_trophies(mode,object_type,topic_id,max_questions,total_size,timer,sim_answers,hints):
                html += render_to_string('quizz/object_content/trophy_display_2.html', {'trophy': trophy})


            return HttpResponse(html)
        except Exception as e:
            return HttpResponse(f"<p>Erreur lors du calcul des trophées : {e}</p>")
        

def get_expected_trophies(mode,object_type,topic_id,max_questions,total_size,timer,sim_answers,hints,damaged=False):
    trophies = []
    expected_animals = []
    imageurl = None
    if object_type=='lecture':
        lecture = Lecture.objects.get(id=topic_id)
        if lecture.image:
            imageurl = lecture.image.url
    elif object_type=='subject':
        subject = Subject.objects.get(id=topic_id)
        if subject.image:
            imageurl = subject.image.url
    levels=[]
    if mode.name=="Perfect":
        levels=[1,2]
    elif mode.name=="Normal":
        levels=[3,4]
    elif mode.name=="Error-free":
        levels=[5,6]
    levels.append(7)
    is_lecture = (object_type=='lecture')
    if max_questions >= total_size:
        completeurl ="/quizz/svg/completion/complete.svg"
        expected_animals = Animal.objects.filter(timer=timer,complete=True,is_lecture=is_lecture, level__in=levels).order_by('level')
    elif max_questions >= 15:
        completeurl ="/quizz/svg/completion/incomplete.svg"
        expected_animals = Animal.objects.filter(timer=timer,complete=False,is_lecture=is_lecture, level__in=levels).order_by('level')
    
    trophy_type = "standard"
    if not sim_answers:
        if hints:
            trophy_type = "meticulous"
        else:
            trophy_type = "brilliant"
    elif not hints:
        trophy_type = "resourceful"
    
    baseurl = f"/quizz/svg/base/{trophy_type}.svg"
    for expected_animal in expected_animals:
        
        animalurl = f"/quizz/svg/animal/{expected_animal}.svg"
        levelurl = f"/quizz/svg/levels/level_{expected_animal.level}.svg"
        timelevel = expected_animal.timer.level
        habitat="earth"
        if timelevel == 1:
            habitat="water"
        elif timelevel == 2:
            habitat="wind"
        habitaturl = f"/quizz/svg/habitat/{habitat}.svg"
        
        trophies.append({"baseurl":baseurl,
                         "trophy_type":trophy_type,
                         "animalurl":animalurl,
                         "damaged":damaged,
                         "levelurl":levelurl,
                         "habitaturl":habitaturl,
                         "imageurl":imageurl,
                         "completeurl":completeurl})
    print(hints)
    return trophies

def trophy(request,object_type,id):
    user = request.user
    trophy = None
    is_lecture = False
    if object_type=='lecture':
        is_lecture = True
        trophy = get_object_or_404(LectureTrophy,pk=id)
        topic_id = trophy.lecture.id
    else:
        trophy = get_object_or_404(SubjectTrophy,pk=id)
        topic_id = trophy.subject.id
    mode = trophy.mode
    sim_answers = 1 if mode.sim_answers else 0
    hints = 1 if mode.hints else 0
    animal = mode.animal
    level = animal.level
    complete = 1 if animal.complete else 0
    mode_level = 0
    timer = trophy.mode.animal.timer
    if level in [3,4]:
        mode_level = 1
    elif level in [5,6,7]:
        mode_level = 2

    best_trophy=False
    if complete and (not hints) and (not sim_answers) and timer.level==2 and mode_level==2 and level==7 and mode.current:
        best_trophy=True

    trophies_included, trophies_excluded = get_included_trophies(trophy,is_lecture)
    
    renewed_trophy, complete_trophy, levelup_trophy, timerup_trophy, no_sim_trophy, no_hint_trophy = get_upgraded_trophies(trophy, complete,level,timer,is_lecture,sim_answers,hints)
    trophy = dict_trophy(trophy)
    
    context={'trophy_root':trophy,
             'renewed_trophy':renewed_trophy,
             'action':object_type,
             'topic_id':topic_id,
             'level':level,
             'mode_level':mode_level,
             'sim_answers':sim_answers,
             'hints':hints,
             'complete':complete,
             'complete_trophy':complete_trophy,
             'levelup_trophy':levelup_trophy,
             'timerup_trophy':timerup_trophy,
             'no_sim_trophy':no_sim_trophy,
             'no_hint_trophy':no_hint_trophy,
             'best_trophy':best_trophy,
             'trophies_included':trophies_included,
             'trophies_excluded':trophies_excluded
             }
    
    return render(request, 'quizz/trophy.html',context)

def get_included_trophies(trophy,is_lecture):
    if not trophy.mode.current:
        return[],[]
    trophies_included = []
    trophies_excluded=[]
    animals = Animal.objects.filter(is_lecture=is_lecture).order_by('level')
    for craft_sim_answers in [True,False]:
        for craft_hints in [True,False]:
            for animal in animals:
                craft_trophy = copy.deepcopy(trophy)
                craft_trophy.mode.animal = animal
                craft_trophy.mode.sim_answers = craft_sim_answers
                craft_trophy.mode.hints = craft_hints
                if trophy_superiority(trophy,craft_trophy):
                    dict_craft_trophy = dict_trophy(craft_trophy)
                    dict_craft_trophy["trophy"]=None
                    trophies_included.append(dict_craft_trophy)
                else:
                    dict_craft_trophy = dict_trophy(craft_trophy)
                    dict_craft_trophy["trophy"]=None
                    trophies_excluded.append(dict_craft_trophy)
    return trophies_included, trophies_excluded

def get_upgraded_trophies(trophy, complete,level,timer,is_lecture,sim_answers,hints):
    print(complete,level,timer,is_lecture,sim_answers,hints)
    renewed_trophy = None
    complete_trophy = None
    levelup_trophy = None
    timerup_trophy = None
    no_sim_trophy = None
    no_hint_trophy = None
    if not complete:
        complete_trophy = copy.deepcopy(trophy)
        complete_trophy.mode.animal = Animal.objects.get(level=level,timer=timer,complete=True,is_lecture=is_lecture)
        complete_trophy = dict_trophy(complete_trophy)
        complete_trophy['improvement']=True
        #complete_trophy['trophy'] = None
    
    if level<7:
        levelup_trophy = copy.deepcopy(trophy)
        levelup_trophy.mode.animal = Animal.objects.get(level=level+1,timer=timer,complete=complete,is_lecture=is_lecture)
        levelup_trophy = dict_trophy(levelup_trophy)
        levelup_trophy['improvement']=True
        #levelup_trophy['trophy'] = None
    
    if timer.level < 2:
        timerup_trophy = copy.deepcopy(trophy)
        timerup_trophy.mode.animal = Animal.objects.get(level=level,timer=TimerMode.objects.get(level=timer.level+1),complete=complete,is_lecture=is_lecture)
        timerup_trophy = dict_trophy(timerup_trophy)
        timerup_trophy['improvement']=True
        #timerup_trophy['trophy'] = None
    
    if sim_answers:
        no_sim_trophy = copy.deepcopy(trophy)
        no_sim_trophy.mode.sim_answers = False
        no_sim_trophy = dict_trophy(no_sim_trophy)
        no_sim_trophy['improvement']=True
        #no_sim_trophy['trophy'] = None
    
    if hints:
        no_hint_trophy = copy.deepcopy(trophy)
        no_hint_trophy.mode.hints = False
        no_hint_trophy = dict_trophy(no_hint_trophy)
        no_hint_trophy['improvement']=True
        #no_hint_trophy['trophy'] = None
    
    trophy = dict_trophy(trophy)
    if not trophy['trophy'].mode.current:
        renewed_trophy = copy.deepcopy(trophy)
        renewed_trophy['trophy'] = None

    return renewed_trophy, complete_trophy, levelup_trophy, timerup_trophy, no_sim_trophy, no_hint_trophy


def toggle_discard(request,object_type, id):
    print("toggle discard called")
    if request.method == "POST":
        if object_type == 'lecture':
            object = Lecture.objects.get(id=id)
        else:
            object = Subject.objects.get(id=id)

        if request.user.is_authenticated:
            print("authenticated")
            user = request.user
            if user in object.user_discards.all(): 
                object.user_discards.remove(user)
                discarded = False
            else:
                object.user_discards.add(user)
                discarded = True
        else:
            # visitor ID via session
            visitor_id = request.session.session_key

            discards = object.visitor_discards
            if visitor_id in discards:
                discards.remove(visitor_id)
                discarded = False
            else:
                discards.append(visitor_id)
                discarded = True
            object.visitor_discards = discards
            object.save()

        return JsonResponse({
    "discarded": discarded
})
    return JsonResponse({"error": "Invalid request"}, status=400)

def toggle_like(request,object_type,id):
    if request.method == "POST":
        if object_type == 'lecture': 
            object = Lecture.objects.get(id=id)
        else:
            object = Subject.objects.get(id=id)
        
        if request.user.is_authenticated:
            user = request.user
            if user in object.user_likes.all():
                object.user_likes.remove(user)
                liked = False
            else:
                object.user_likes.add(user)
                liked = True
        else:
            # visitor ID via session
            visitor_id = request.session.session_key

            likes = object.visitor_likes
            if visitor_id in likes:
                likes.remove(visitor_id)
                liked = False
            else:
                likes.append(visitor_id)
                liked = True
            object.visitor_likes = likes
            object.save()

        return JsonResponse({
            "liked": liked,
            "count": object.user_likes.count() + len(object.visitor_likes)
        })
    return JsonResponse({"error": "Invalid request"}, status=400)

def website_stats(request):
    if not request.user.is_staff:
        return forbidden_request()
    today = timezone.now()
    yesterday = today - timedelta(days=1)
    last_week = today - timedelta(weeks=1)
    last_month = today - timedelta(days=30)
    logs = RequestLog.objects.filter(Q(user__isnull=False) | (Q(visitor_id__isnull=False) & ~Q(visitor_id="")))
    logs_anonymous = RequestLog.objects.filter(Q(visitor_id__isnull=False) & ~Q(visitor_id=""))
    logs_anonymous_yesterday = logs_anonymous.filter(timestamp__gte=yesterday)
    logs_anonymous_last_week = logs_anonymous.filter(timestamp__gte=last_week)
    logs_anonymous_last_month = logs_anonymous.filter(timestamp__gte=last_month)
    logs_authenticated = RequestLog.objects.filter(user__isnull=False)
    logs_authenticated_yesterday = logs_authenticated.filter(timestamp__gte=yesterday)
    logs_authenticated_last_week = logs_authenticated.filter(timestamp__gte=last_week)
    logs_authenticated_last_month = logs_authenticated.filter(timestamp__gte=last_month)
    questions_asked = logs.filter(path__startswith="/game/")
    
    quizzes_anonymous = Quizz.objects.filter(user__isnull=True)
    #trophies = TrophyMode.objects.filter(user__is_staff=False)
    users = User.objects.filter(is_staff=False)
    context = {
        #"trophies_amount":{
        #    "day":trophies.filter(creation_date__gte=yesterday).count(),
        #    "week":trophies.filter(creation_date__gte=last_week).count(),
        #    "month":trophies.filter(creation_date__gte=last_month).count()
         #   },
        "games_amount":{
            "anonymous":{
            "ever":quizzes_anonymous.count(),
            "day":quizzes_anonymous.filter(creation_date__gte=yesterday).count(),
            "week":quizzes_anonymous.filter(creation_date__gte=last_week).count(),
            "month":quizzes_anonymous.filter(creation_date__gte=last_month).count()
            }},
        "questions_asked_amount":{
            "ever":questions_asked.count(),
            "day":questions_asked.filter(timestamp__gte=yesterday).count(),
            "week":questions_asked.filter(timestamp__gte=last_week).count(),
            "month":questions_asked.filter(timestamp__gte=last_month).count()
            },
        "accounts_amount":{
            "ever":users.count(),
            "day":users.filter(date_joined__gte=yesterday).count(),
            "week":users.filter(date_joined__gte=last_week).count(),
            "month":users.filter(date_joined__gte=last_month).count()
            },
        "visitors":{
            "anonymous":{
                "ever":logs_anonymous.values("visitor_id").distinct().count(),
                "day":logs_anonymous_yesterday.values("visitor_id").distinct().count(),
                "week":logs_anonymous_last_week.values("visitor_id").distinct().count(),
                "month":logs_anonymous_last_month.values("visitor_id").distinct().count()
                },
            "authenticated":{
                "day":logs_authenticated.values("user").distinct().count(),
                "day":logs_authenticated_yesterday.values("user").distinct().count(),
                "week":logs_authenticated_last_week.values("user").distinct().count(),
                "month":logs_authenticated_last_month.values("user").distinct().count()
                }
            }
        #"most_played_lectures":{
        #        "day":,
        #        "week":,
        #        "month"
        #    },
        #"most_played_subjects":{
        #        "day":,
        #        "week":,
        #        "month"
        #    }
        }
    return render(request, 'quizz/website_stats.html',context={"context":context})

def generate_video(request, id):
    video_task(id)
                
    return JsonResponse({
        "success": f"True"
    })


@staff_member_required  # uniquement les admins
def logs(request):
    log_folder = "/home/teqa0342/logs"
    passenger_path = os.path.join(log_folder,"passenger.log")
    process_tasks_path = os.path.join(log_folder,"process_tasks.log")
    try:
        with open(passenger_path, "r", errors="replace") as f:
            lines = f.readlines()
        last_200 = lines[-200:]
        passenger = "".join(last_200)
        with open(process_tasks_path, "r", errors="replace") as f:
            lines = f.readlines()
        last_200 = lines[-200:]
        process_tasks = "".join(last_200)
    except FileNotFoundError:
        passenger = "Fichier introuvable."
        process_tasks = "Fichier introuvable."
    except PermissionError:
        passenger = "Permission refusée."
        process_tasks = "Permission refusée."
    return render(request,'quizz/logs.html', context={"passenger":passenger,
                                                      "process_tasks":process_tasks})