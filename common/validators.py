from django.core.validators import RegexValidator

phone_validator = RegexValidator(
    # Requires 7-15 actual digit characters (the ITU E.164 range), while
    # still allowing a leading '+' and spaces/hyphens/parentheses/dots as
    # separators. The lookahead rejects strings made up only of punctuation
    # (e.g. "----------") or with too few/too many digits, while the main
    # pattern rejects letters and other invalid characters.
    regex=r"^(?=(?:\D*\d){7,15}\D*$)\+?[0-9\s().\-]{7,20}$",
    message=(
        "Enter a valid phone number containing 7 to 15 digits, optionally "
        "with a leading '+', spaces, hyphens, dots or parentheses."
    ),
)
