from resume_screening.domain.column_mapping import (
    ColumnField,
    compute_layout_signature,
    detect_column_mapping,
)


def test_detect_column_mapping_when_standard_campus_headers() -> None:
    headers = [
        "Timestamp",
        "Full Name",
        "Email ID",
        "Mobile No.",
        "Google Drive Link",
        "College",
    ]

    result = detect_column_mapping(headers)

    assert result.mappings == {
        ColumnField.NAME: "Full Name",
        ColumnField.EMAIL: "Email ID",
        ColumnField.PHONE: "Mobile No.",
        ColumnField.RESUME_URL: "Google Drive Link",
    }
    assert result.unmapped_headers == ("Timestamp", "College")
    assert result.missing_required == ()


def test_detect_column_mapping_when_fuzzy_headers_present() -> None:
    headers = ["Applicant Names", "E-Mail Adress", "Resume Urls"]

    result = detect_column_mapping(headers)

    assert result.mappings[ColumnField.NAME] == "Applicant Names"
    assert result.mappings[ColumnField.EMAIL] == "E-Mail Adress"
    assert result.mappings[ColumnField.RESUME_URL] == "Resume Urls"
    assert result.missing_required == ()


def test_detect_column_mapping_when_resume_url_missing() -> None:
    headers = ["Name", "Email", "Phone"]

    result = detect_column_mapping(headers)

    assert result.missing_required == (ColumnField.RESUME_URL,)


def test_compute_layout_signature_when_punctuation_or_case_differs() -> None:
    sig_a = compute_layout_signature(["Full Name", "Email-ID", "Resume Link"])
    sig_b = compute_layout_signature(["full name", "email id", "resume  link"])

    assert sig_a == sig_b
    assert len(sig_a) == 64
