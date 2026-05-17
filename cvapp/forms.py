from django import forms

class CVAnalysisForm(forms.Form):
    """Form for CV PDF upload and analysis"""
    cv_file = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf'
        }),
        help_text="Upload your CV as a PDF file"
    )
    cv_id = forms.IntegerField(widget=forms.HiddenInput(), required=False)
