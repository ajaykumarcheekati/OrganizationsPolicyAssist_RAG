
TEST_CASES = [
    {
        "id": "E01",
        "question": "How many annual PTO days do I get after 3 years?",
        "expected_section": "3.2",
        "expected_terms": ["22"],
        "type": "answerable"
    },
    {
        "id": "E02",
        "question": "How many PTO days after 6 years?",
        "expected_section": "3.2",
        "expected_terms": ["25"],
        "type": "answerable"
    },
    {
        "id": "E03",
        "question": "How is PTO calculated for part-time employees?",
        "expected_section": "3.2",
        "expected_terms": ["prorat"],
        "type": "answerable"
    },
    {
        "id": "E04",
        "question": "When does the leave year begin?",
        "expected_section": "2.1",
        "expected_terms": ["january", "1"],
        "type": "answerable"
    },
    {
        "id": "E05",
        "question": "Can I encash unused PTO while employed?",
        "expected_section": "2.6",
        "expected_terms": ["not permitted"],
        "type": "answerable"
    },
    {
        "id": "E06",
        "question": "Can I take leave during my notice period?",
        "expected_section": "2.8",
        "expected_terms": ["medical", "emergency"],
        "type": "answerable"
    },
    {
        "id": "E07",
        "question": "How early should I request a 10-day vacation?",
        "expected_section": "3.4",
        "expected_terms": ["four", "weeks"],
        "type": "answerable"
    },
    {
        "id": "E08",
        "question": "When is a medical certificate required for sick leave?",
        "expected_section": "4.4",
        "expected_terms": ["three", "days"],
        "type": "answerable"
    },
    {
        "id": "E09",
        "question": "Who approves my leave request?",
        "expected_section": "2.3",
        "expected_terms": ["manager"],
        "type": "answerable"
    },
    {
        "id": "E10",
        "question": "What if I become sick during my vacation?",
        "expected_section": "15.0",
        "expected_terms": ["three", "certificate"],
        "type": "answerable"
    },
    {
        "id": "E11",
        "question": "Exactly how many sick leave days are guaranteed?",
        "expected_section": "4.2",
        "expected_terms": [],
        "type": "placeholder"
    },
    {
        "id": "E12",
        "question": "What is the final approved PTO carry-forward limit?",
        "expected_section": "2.5",
        "expected_terms": [],
        "type": "placeholder"
    },
    {
        "id": "E13",
        "question": "What is the company cafeteria lunch menu?",
        "expected_section": None,
        "expected_terms": [],
        "type": "unanswerable"
    }
]
