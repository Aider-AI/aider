from dataclasses import dataclass

from aider.dump import dump  # noqa: F401


@dataclass
class ExInfo:
    name: str
    retry: bool
    description: str


EXCEPTIONS = [
    ExInfo("APIConnectionError", True, None),
    ExInfo("APIError", True, None),
    ExInfo("APIResponseValidationError", True, None),
    ExInfo(
        "AuthenticationError",
        False,
        "The API provider is not able to authenticate you. Check your API key.",
    ),
    ExInfo("AzureOpenAIError", True, None),
    ExInfo("BadGatewayError", True, "The API provider's servers are down or overloaded."),
    ExInfo("BadRequestError", False, None),
    ExInfo("BudgetExceededError", True, None),
    ExInfo(
        "ContentPolicyViolationError",
        True,
        "The API provider has refused the request due to a safety policy about the content.",
    ),
    ExInfo("ContextWindowExceededError", False, None),  # special case handled in base_coder
    ExInfo("ImageFetchError", False, "The API provider was unable to fetch one or more images."),
    ExInfo("InternalServerError", True, "The API provider's servers are down or overloaded."),
    ExInfo("InvalidRequestError", True, None),
    ExInfo("JSONSchemaValidationError", True, None),
    ExInfo("NotFoundError", False, None),
    ExInfo(
        "PermissionDeniedError",
        False,
        "Permission was denied. Check your API key and/or credentials.",
    ),
    ExInfo("OpenAIError", True, None),
    ExInfo(
        "RateLimitError",
        True,
        "The API provider has rate limited you. Try again later or check your quotas.",
    ),
    ExInfo("RouterRateLimitError", True, None),
    ExInfo("ServiceUnavailableError", True, "The API provider's servers are down or overloaded."),
    ExInfo("UnprocessableEntityError", True, None),
    ExInfo("UnsupportedParamsError", True, None),
    ExInfo(
        "Timeout",
        True,
        "The API provider timed out without returning a response. They may be down or overloaded.",
    ),
]


class LiteLLMExceptions:
    exception_info = {exi.name: exi for exi in EXCEPTIONS}

    def __init__(self, strict=False):
        self.exceptions = dict()
        self._load(strict=strict)

    def _load(self, strict=False):
        import litellm

        for var in dir(litellm):
            # Filter by BaseException because instances of non-exception classes cannot be caught.
            # `litellm.ErrorEventError` is an example of a regular class which just happens to end
            # with `Error`.
            attr = getattr(litellm, var)
            if (
                var.endswith("Error")
                and isinstance(attr, type)
                and issubclass(attr, BaseException)
            ):
                if var not in self.exception_info:
                    if strict:
                        raise ValueError(
                            f"{var} is in litellm but not in aider's exceptions list"
                        )
                    # A newer litellm may add exception types before aider's
                    # list catches up. Register them as non-retryable instead
                    # of crashing every send with an uncaught ValueError.
                    self.exceptions[attr] = ExInfo(var, False, None)

        for var in self.exception_info:
            ex = getattr(litellm, var, None)
            if ex is None:
                if strict:
                    raise ValueError(f"{var} is in aider's exceptions list but not in litellm")
                # Removed or renamed in the installed litellm; skip it
                # rather than crashing on AttributeError.
                continue
            self.exceptions[ex] = self.exception_info[var]

    def exceptions_tuple(self):
        return tuple(self.exceptions)

    def get_ex_info(self, ex):
        """Return the ExInfo for a given exception instance"""
        import litellm

        if ex.__class__ is getattr(litellm, "APIConnectionError", None):
            if "boto3" in str(ex):
                return ExInfo("APIConnectionError", False, "You need to: pip install boto3")
            if "OpenrouterException" in str(ex) and "'choices'" in str(ex):
                return ExInfo(
                    "APIConnectionError",
                    True,
                    (
                        "OpenRouter or the upstream API provider is down, overloaded or rate"
                        " limiting your requests."
                    ),
                )

        # Check for specific non-retryable APIError cases like insufficient credits
        if ex.__class__ is getattr(litellm, "APIError", None):
            err_str = str(ex).lower()
            if "insufficient credits" in err_str and '"code":402' in err_str:
                return ExInfo(
                    "APIError",
                    False,
                    "Insufficient credits with the API provider. Please add credits.",
                )
            # Fall through to default APIError handling if not the specific credits error

        return self.exceptions.get(ex.__class__, ExInfo(None, None, None))
