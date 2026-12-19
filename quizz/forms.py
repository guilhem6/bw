from django import forms
from urllib.parse import urlencode
from .models import Subject, Lecture, Question, Quizz, QuizzMode, UserSettings, TimerMode, Language, Tag
from django.utils.translation import gettext_lazy as _
from django.utils.safestring import mark_safe

class ImportExcelForm(forms.Form):
    name = forms.CharField(label=_('Name'), required=False)
    short_name = forms.CharField(label=_('ID'), required=False, max_length=30)
    file_path = forms.FileField(
        label=_('Select Excel file'),
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control',
            'data-browse': _('Choose file'),  # Personnaliser le bouton de sélection
            'aria-label': _('Select an Excel file'),  # Texte d'accessibilité pour les lecteurs d'écran
        })
    )

class ObjectFilterForm(forms.Form):
    def as_url(self):
        non_empty_data = {key: value for key, value in self.cleaned_data.items() if value}
        return urlencode(non_empty_data)
    
    def filter_queryset(self, queryset, **kwargs):
        filters = {}
        for field in self.fields:
            if self.cleaned_data.get(field):
                if field=='user':
                    filters[f"{field}__username__icontains"] = self.cleaned_data.get(field)
                else:
                    filters[f"{field}__icontains"] = self.cleaned_data.get(field)

        return queryset.filter(**filters, **kwargs)

class SubjectFilterForm(ObjectFilterForm):
    name = forms.CharField(label=_('Name'), required=False)
    short_name = forms.CharField(label=_('ID'), required=False)
    language = forms.ModelChoiceField(
        queryset=Language.objects.all(),
        label=_("Language"),
        required=False,
        empty_label=_("Select a language")
    )
    def filter_queryset(self, queryset):
        if not self.is_valid():
            return queryset

        for field, value in self.cleaned_data.items():
            if not value:
                continue

            # TEXT FIELDS → icontains
            if field in ["user"]:  # add other CharFields here
                queryset = queryset.filter(**{f"{field}__icontains": value})

            # FOREIGN KEYS → exact match
            elif field == "language":
                queryset = queryset.filter(language=value)

        return queryset
    

class TrophyFilterForm(ObjectFilterForm):
    description = forms.CharField(label=_('Description'), required=False)
    origin = forms.CharField(label=_('Origin'), required=False)

class CatalogFilterForm(SubjectFilterForm):
    user = forms.CharField(label=_('Owner'), required=False)
    language = forms.ModelChoiceField(
        queryset=Language.objects.all(),
        label=_("Language"),
        required=False,
        empty_label=_("Select a language")
    )
    def filter_queryset(self, queryset):
        if not self.is_valid():
            return queryset

        for field, value in self.cleaned_data.items():
            if not value:
                continue

            # TEXT FIELDS → icontains
            if field in ["user"]:  # add other CharFields here
                queryset = queryset.filter(**{f"{field}__icontains": value})

            # FOREIGN KEYS → exact match
            elif field == "language":
                queryset = queryset.filter(language=value)

        return queryset

class LectureFilterForm(ObjectFilterForm):
    name = forms.CharField(label=_('Name'), required=False)

class QuestionFilterForm(ObjectFilterForm):
    question = forms.CharField(label=_('Question'), required=False)
    answer = forms.CharField(label=_('Answer'), required=False)

class QuizzFilterForm(ObjectFilterForm):
    name = forms.CharField(label=_('Name'), required=False)

class SubjectUpdateForm(forms.ModelForm):
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all().order_by('name'),  # 👈 tri alphabétique
        required=False,
        widget=forms.SelectMultiple
    )
    class Meta:
        model = Subject
        fields = ['name', 'short_name', 'private', 'language','description','image','tags']
        labels = {
            'name': _('Name'),
            'short_name': _('id'),
            'private':_('Private'),
            'language': _('Language'),
            'description':_('Description'),
            'image':_('Image'),
            'tags':_('Tags')
        }

class LectureUpdateForm(forms.ModelForm):
    sources = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text="Une source par ligne"
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all().order_by('name'),  # 👈 tri alphabétique
        required=False,
        widget=forms.SelectMultiple
    )
    class Meta:
        model = Lecture
        fields = ['name','content','sources','image','tags']
        labels = {
            'name': _('Name'),
            'content': _('Content'),
            'sources': _('Sources'),
            'image':_('Image'),
            'tags':_('Tags')
        } 
        widgets = {
            'content': forms.Textarea(attrs={'rows': 5, 'cols': 40}),  # Définir 'content' comme textarea
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['sources']:
            value = getattr(self.instance, field_name, None)
            if value:
                self.initial[field_name] = "\n".join(value)
            else:
                self.initial[field_name]=''
    
    def clean_sources(self):
        data = self.cleaned_data.get('sources', '')
        return [s.strip() for s in data.splitlines() if s.strip()]

class QuestionUpdateForm(forms.ModelForm):
    sources = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text="Une source par ligne"
    )
    suggestions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text="Une suggestion par ligne"
    )

    class Meta:
        model = Question
        fields = ['question','answer','image','suggestions','sources']
        labels = {
            'question': _('Question'),
            'answer': _('Answer'),
            'image': _('Image'),
            'suggestions': _('Suggestions'),
            'sources': _('Sources'),
        }
        widgets = {
            'question': forms.Textarea(attrs={'rows': 5, 'cols': 40}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # 🔁 JSON list → textarea string
        for field_name in ['sources', 'suggestions']:
            value = getattr(self.instance, field_name, None)
            if value:
                self.initial[field_name] = "\n".join(value)
            else:
                self.initial[field_name]=None

    def clean_sources(self):
        data = self.cleaned_data.get('sources', '')
        return [s.strip() for s in data.splitlines() if s.strip()]

    def clean_suggestions(self):
        data = self.cleaned_data.get('suggestions', '')
        return [s.strip() for s in data.splitlines() if s.strip()]

class QuizzUpdateForm(forms.ModelForm): 
    class Meta:
        model = Quizz
        fields = ['name']#,'mode','hints','timer']
        labels = {
            'name': _('Name'),
            #'mode': _('Mode'),
            #'hints' : _('With hints'),
            #'timer' : _('Timer mode'),
            }

class IconModelChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return mark_safe(f'{obj.icon} {obj.name}')
    

class CreateQuizzForm(forms.Form):
    quizz_name = forms.CharField(label=_('Name'), required=False)
    max_questions = forms.IntegerField(min_value=1, label=_('🐾 Amount of questions'))
    mode = IconModelChoiceField(queryset=QuizzMode.objects.order_by('level'), label=_('🐾 Mode'),  empty_label=None)
    timer = IconModelChoiceField(queryset=TimerMode.objects.order_by('level'), label=_('🐾 Timer mode'),  empty_label=None)
    hints = forms.BooleanField(label = _('🔘 Use hints'), initial=True, required=False)
    sim_answers = forms.BooleanField(label = _('🔘 Accept similar answers'), initial=False, required=False)
    def __init__(self, *args, **kwargs):
        # Tu peux passer une variable custom dans les kwargs pour déterminer le max
        max_questions_available = kwargs.pop('max_questions_available', None)
        super().__init__(*args, **kwargs)

        if max_questions_available:
            self.fields['max_questions'].max_value = max_questions_available
            self.fields['max_questions'].widget.attrs['max'] = max_questions_available  # Pour le HTML5 aussi
 
class UserSettingsForm(forms.ModelForm):
    class Meta:
        model = UserSettings
        fields = ['dark_mode', 'language']
        labels = {
            'dark_mode': _('Dark mode'),
            'language': _('Language')
        }

class QuestionGenerationForm(forms.Form):
    num_questions = forms.IntegerField(label=_("Nombre de questions / 4000 caractères"), min_value=1, max_value=20, initial=10)
    using_content = forms.BooleanField(label = _('Using lecture content'), initial=True, required=False)
    prompt = forms.CharField(
        label=_("or custom prompt"),
        max_length=8191,
        widget=forms.Textarea(attrs={'rows': 3}),
        required=False 
    )