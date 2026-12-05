# ABOUTME: Turns configured proposal fields into accessible Django form widgets.
# ABOUTME: Gives global, optional, and custom inputs stable, distinct names.

from typing import TypedDict

from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from core.models import FieldType, GlobalFormField, StandardOptionalField

from .form_assembly import DynamicFields
from .models import CustomQuestion


def validate_upload_size(upload: UploadedFile) -> None:
    if upload.size is not None and upload.size > 10 * 1024 * 1024:
        raise ValidationError("Upload a file no larger than 10 MB.")


class ProposalFieldsForm(forms.Form):
    def add_field(self, prefix: str, config: GlobalFormField | StandardOptionalField | CustomQuestion) -> None:
        label = config.label
        required = isinstance(config, (GlobalFormField, CustomQuestion)) and config.is_required
        css = "mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-stone-950"
        if config.field_type == FieldType.LONG_TEXT:
            field: forms.Field = forms.CharField(widget=forms.Textarea(attrs={"rows": 4, "class": css}))
        elif config.field_type == FieldType.SINGLE_SELECT:
            choices = [(value, value) for value in config.options]
            field = forms.ChoiceField(
                choices=[("", "Choose an option"), *choices], widget=forms.Select(attrs={"class": css})
            )
        elif config.field_type == FieldType.MULTI_SELECT:
            field = forms.MultipleChoiceField(
                choices=[(value, value) for value in config.options],
                widget=forms.SelectMultiple(attrs={"class": css}),
            )
        elif config.field_type == FieldType.FILE_UPLOAD:
            field = forms.FileField(
                widget=forms.ClearableFileInput(attrs={"class": css}), validators=[validate_upload_size]
            )
        elif prefix == "global" and label.casefold() == "email":
            field = forms.EmailField(widget=forms.EmailInput(attrs={"class": css, "autocomplete": "email"}))
        elif prefix == "optional" and label.casefold() == "speaker links":
            field = forms.URLField(widget=forms.URLInput(attrs={"class": css}))
        else:
            field = forms.CharField(widget=forms.TextInput(attrs={"class": css}))

        field.label = label
        field.required = required
        self.fields[f"{prefix}_{config.pk}"] = field


def global_fields_form(
    data: QueryDict | None = None, files: MultiValueDict[str, UploadedFile] | None = None
) -> ProposalFieldsForm:
    form = ProposalFieldsForm(data, files)
    for config in GlobalFormField.objects.filter(is_active=True):
        form.add_field("global", config)
    return form


class DynamicFormContext(TypedDict):
    optional_form: ProposalFieldsForm
    question_forms: list[tuple[str, ProposalFieldsForm]]


def dynamic_form_context(
    fields: DynamicFields, data: QueryDict | None = None, files: MultiValueDict[str, UploadedFile] | None = None
) -> DynamicFormContext:
    optional_form = ProposalFieldsForm(data, files)
    for config in fields["optional_fields"]:
        optional_form.add_field("optional", config)

    question_forms = []
    for questions in fields["custom_questions"].values():
        if questions:
            form = ProposalFieldsForm(data, files)
            for question in questions:
                form.add_field("custom", question)
            question_forms.append((questions[0].meetup.name, form))

    return {"optional_form": optional_form, "question_forms": question_forms}
