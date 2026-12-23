"""Color themes. A theme only supplies defaults: explicit color options win."""

THEMES = {
    "dark": dict(
        user_input_color="#32FF32",
        tool_error_color="#FF3333",
        tool_warning_color="#FFFF00",
        assistant_output_color="#00FFFF",
        code_theme="monokai",
        tool_output_color="#C0C0C0",
        completion_menu_color="#E0E0E0",
        completion_menu_bg_color="#202020",
        completion_menu_current_color="#000000",
        completion_menu_current_bg_color="#00FFFF",
    ),
    "light": dict(
        user_input_color="green",
        tool_error_color="red",
        tool_warning_color="#FFA500",
        assistant_output_color="blue",
        code_theme="default",
        tool_output_color="#404040",
        completion_menu_color="#000000",
        completion_menu_bg_color="#E8E8E8",
        completion_menu_current_color="#FFFFFF",
        completion_menu_current_bg_color="#0000AA",
    ),
    # Pure, widely separated colors; errors and warnings avoid a red/green only contrast
    "high-contrast": dict(
        user_input_color="#FFFFFF",
        tool_output_color="#FFFFFF",
        tool_error_color="#FF00FF",
        tool_warning_color="#FFFF00",
        assistant_output_color="#00FFFF",
        code_theme="github-dark",
        completion_menu_color="#FFFFFF",
        completion_menu_bg_color="#000000",
        completion_menu_current_color="#000000",
        completion_menu_current_bg_color="#FFFF00",
    ),
}
CHOICES = [*THEMES, "no-color"]


def apply_theme(args, parser):
    """Fill in the colors of args.theme for options the user did not set."""
    if args.theme == "no-color":
        args.pretty = False
        return
    # Options that took their default: not given on the command line, env or a config file
    defaulted = parser.get_source_to_settings_dict().get("defaults", {})
    for option, value in THEMES.get(args.theme, {}).items():
        default = parser.get_default(option)
        flag = "--" + option.replace("_", "-")
        if getattr(args, option) == default and (default is None or flag in defaulted):
            setattr(args, option, value)
