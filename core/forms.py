from django import forms
from django.contrib.auth.forms import UserCreationForm

from core.models import WEEKDAYS, Participant, Restriction


class CatalogFilterForm(forms.Form):
    q = forms.CharField(label="Название", required=False)
    district = forms.ChoiceField(label="Район", required=False)
    weekday = forms.TypedChoiceField(label="День недели", required=False, coerce=int, empty_value=None,
                                     choices=[("", "Любой")] + WEEKDAYS)
    cost = forms.ChoiceField(label="Стоимость", required=False,
                             choices=[("", "Любая"), ("free", "Бесплатно"), ("paid", "Платно")])
    cost_max = forms.DecimalField(label="Не дороже, руб.", required=False, min_value=0)

    def __init__(self, *args, districts=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["district"].choices = [("", "Любой")] + [(d, d) for d in districts]


class ProfileForm(forms.ModelForm):
    restrictions = forms.ModelMultipleChoiceField(
        label="Ограничения", queryset=Restriction.objects.all(), required=False,
        widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = Participant
        fields = ["age", "height_cm", "shoe_size", "budget", "restrictions"]


class RegisterForm(UserCreationForm):
    age = forms.IntegerField(label="Возраст", min_value=1, max_value=120)

    class Meta(UserCreationForm.Meta):
        fields = ["username"]


class CatalogImportForm(forms.Form):
    file = forms.FileField(label="Файл каталога продавца (CSV, UTF-8)")
