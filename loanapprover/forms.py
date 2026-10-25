from django import forms

BINARY = ((1, 'Yes'), (0, 'No'))

class ApplicationForm(forms.Form):
    applicant_name = forms.CharField(label='Your name', max_length=120)
    email = forms.EmailField(label='Email (optional)', required=False)
    mobile = forms.RegexField(r'^\+?[0-9 ()-]{7,30}$', label='Phone (optional)', max_length=30, required=False)
    coapplicant_name = forms.CharField(label='Co-applicant name (optional)', max_length=120, required=False)
    gender = forms.TypedChoiceField(choices=((1, 'Male'), (0, 'Female')), coerce=int)
    marital = forms.TypedChoiceField(label='Married', choices=BINARY, coerce=int)
    education = forms.TypedChoiceField(choices=((0, 'Graduate'), (1, 'Not graduate')), coerce=int)
    selfemployment = forms.TypedChoiceField(label='Self-employed', choices=BINARY, coerce=int)
    dependents = forms.ChoiceField(choices=[(v,v) for v in ('0','1','2','3+')])
    property_area = forms.ChoiceField(label='Property area', choices=[(v,v.title()) for v in ('rural','semi urban','urban')])
    income = forms.FloatField(label='Monthly applicant income', min_value=0, max_value=1000000000, widget=forms.NumberInput(attrs={'step':'0.01'}))
    co_income = forms.FloatField(label='Monthly co-applicant income', min_value=0, max_value=1000000000, initial=0, widget=forms.NumberInput(attrs={'step':'0.01'}))
    loan_amount = forms.FloatField(label='Loan amount (in thousands)', min_value=0.01, max_value=1000000000, widget=forms.NumberInput(attrs={'step':'0.01'}))
    loan_term = forms.IntegerField(label='Loan term (months)', min_value=1, max_value=480, initial=360)
    credit_history = forms.TypedChoiceField(label='Credit history meets guidelines', choices=BINARY, coerce=int, help_text='Select Yes if your credit history meets the applicable guidelines. Having an existing loan does not automatically mean No.')

    def clean(self):
        data = super().clean()
        if data.get('income', 0) + data.get('co_income', 0) <= 0:
            raise forms.ValidationError('Applicant or co-applicant income must be greater than zero.')
        return data
