import json
import unittest
from assistant_core.evidence import source_span
from assistant_core.schemas import validate_analysis


class EvidenceTests(unittest.TestCase):
    def test_formatting_resolves_to_exact_original_span(self):
        text = 'Before: a long-term\n  relationship with "clients". After.'
        quote = 'a long\u2011term relationship with \u201cclients\u201d.'
        self.assertEqual(source_span(quote,text), 'a long-term\n  relationship with "clients".')

    def test_word_number_negation_and_code_punctuation_changes_rejected(self):
        for quote,text in [('Built HTML parsing','Built an API'),('Built tests','Never built tests'),
                           ('USD 500','USD 50'),('C++ API','C# API'),('1-5','1\u22125'),
                           ('FastAPI deployment','FastAPI service deployment')]:
            # A verbatim substring is traceable even when the surrounding sentence
            # negates it; semantic grounding, not span matching, must catch that.
            if quote in text:
                continue
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                source_span(quote,text)
        with self.assertRaises(ValueError):
            source_span('Built tests','Built no tests')

    def test_analysis_stores_original_quote_not_model_typography(self):
        job='We want a long-term relationship for future Excel projects.'
        raw={'title':'Excel','summary':'Reporting','requirements':[
            {'description':'Future support','kind':'explicit','category':'constraint',
             'evidence_quote':'long\u2011term relationship'}],
             'tasks':[],'missing_information':[],'budget':None,'deadline':None}
        result=validate_analysis(json.dumps(raw),job)
        self.assertEqual(result.requirements[0].evidence_quote,'long-term relationship')

    def test_no_fuzzy_words_or_omissions(self):
        for quote in ['', 'Built ... using FastAPI', 'Built React services']:
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                source_span(quote,'Built prediction services using FastAPI')
