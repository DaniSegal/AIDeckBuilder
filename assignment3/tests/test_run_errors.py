from deck_machine.run_errors import describe_model_error, describe_program_error


class ApiError(Exception):
    status_code = 429
    code = "insufficient_quota"


def test_an_api_error_gives_its_status_and_code():
    assert describe_model_error(ApiError("secret text")) == "ApiError 429 insufficient_quota"


def test_a_code_that_could_quote_something_is_left_out():
    error = ApiError("secret text")
    error.code = "C:\\Users\\somebody"
    assert describe_model_error(error) == "ApiError 429"


def test_a_program_error_gives_the_file_name_and_line_only():
    try:
        raise KeyError("secret text")
    except KeyError as error:
        described = describe_program_error(error)
    assert described.startswith("KeyError in test_run_errors.py line ")
    assert "secret" not in described and "\\" not in described
