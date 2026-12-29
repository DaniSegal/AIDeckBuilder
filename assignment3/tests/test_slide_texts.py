from deck_machine.slide_texts import is_shown_as_code, list_shape_texts


def texts_of(design_sample, sources, slide_type):
    numbers = {slide.id: number for number, slide in enumerate(design_sample.slides, start=1)}
    content = next(slide for slide in design_sample.slides if slide.type == slide_type)
    return list_shape_texts(content, sources, numbers)


def test_a_code_slide_names_its_input_result_and_result_kind(design_sample, sources):
    texts = texts_of(design_sample, sources, "code")
    assert texts["expected_result"] == ["['lab1', 'lab2']"]
    assert texts["result label"] == ["תוצאה צפויה · נמדד בהרצה"]


def test_a_table_lists_its_cells_row_by_row(design_sample, sources):
    assert texts_of(design_sample, sources, "table")["table"][:4] == ["רמה", "רכיב מרכזי", "מה נחסך", "מה נשאר אצלכם"]


def test_a_hebrew_result_is_not_shown_as_code():
    assert is_shown_as_code("code", "# שלום")
    assert is_shown_as_code("expected_result", "[1, 2]")
    assert not is_shown_as_code("expected_result", "שלום")
    assert not is_shown_as_code("points", "create_agent")
