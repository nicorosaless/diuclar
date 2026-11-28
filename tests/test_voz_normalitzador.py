"""Normalizer bugs heard in the TTS comparison (28/11): every voice reads what the normalizer gives it."""
import unittest

from gencat.voz.normalitzador import dir_en_veu


class NormalitzadorTests(unittest.TestCase):
    def test_postal_code_after_a_colon_is_read_digit_by_digit(self):
        self.assertEqual(dir_en_veu("Codi postal: 25004."), "Codi postal: dos cinc zero zero quatre.")

    def test_slash_date_is_read_as_a_date(self):
        self.assertEqual(dir_en_veu("El termini acaba el 31/01/2026."), "El termini acaba el dissabte, trenta-un de gener.")

    def test_impossible_slash_date_is_left_alone(self):
        self.assertNotIn("de febrer", dir_en_veu("El 31/02/2026."))

    def test_acronyms_are_said_as_people_say_them(self):
        said = dir_en_veu("Necessites l'idCAT, el NIE, l'IBAN i un SMS de l'OAC o del SOC per a la RGC.")
        self.assertEqual(said, "Necessites l'id cat, el ena i e, l'i ban i un essa ema essa de l'o a ce o del soc "
                               "per a la erra ge ce.")

    def test_acronym_inside_a_word_is_untouched(self):
        self.assertEqual(dir_en_veu("Social i associació."), "Social i associació.")


if __name__ == "__main__":
    unittest.main()
