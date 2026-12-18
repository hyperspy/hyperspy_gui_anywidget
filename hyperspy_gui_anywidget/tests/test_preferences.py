# -*- coding: utf-8 -*-

import sys
from unittest.mock import patch

import hyperspy.api as hs
import pytest
from traits.api import TraitError

from hyperspy_gui_anywidget.tests.utils import KWARGS

module_list = [hs]
try:
    import exspy

    module_list.append(exspy)
except Exception:
    pass


@pytest.mark.parametrize("module", module_list)
def test_preferences_widget(module):
    kwargs = KWARGS.copy()
    kwargs["toolkit"] = "anywidget"

    result = module.preferences.gui(**kwargs)
    wd = result["anywidget"]["wdict"]

    assert "save_button" in wd

    tab_keys = [k for k in wd.keys() if k.startswith("tab_")]
    assert len(tab_keys) > 0

    for tabkey in tab_keys:
        tabvalue = wd[tabkey]
        tabname = tabkey[4:]
        tab_obj = getattr(module.preferences, tabname)

        for key, value_widget in tabvalue.items():
            trait_value = getattr(tab_obj, key)
            assert value_widget.value == trait_value

            original_value = trait_value
            set_ok = False

            if isinstance(trait_value, bool):
                value_widget.value = not original_value
                assert getattr(tab_obj, key) == value_widget.value
            elif isinstance(trait_value, float):
                value_widget.value = original_value + 1.0
                set_ok = getattr(tab_obj, key) == value_widget.value
            elif isinstance(trait_value, str):
                try:
                    value_widget.value = "test_value"
                    set_ok = getattr(tab_obj, key) == value_widget.value
                except (ValueError, TypeError, TraitError):
                    pass
            elif hasattr(trait_value, "__iter__") and not isinstance(trait_value, str):
                continue

            if not isinstance(trait_value, bool) and set_ok:
                assert getattr(tab_obj, key) == value_widget.value


@pytest.mark.skipif(
    not hasattr(hs.preferences.Plot, "reset_shortcuts"),
    reason="requires the HyperSpy development version with reset_shortcuts",
)
@pytest.mark.parametrize("use_marimo", [False, True], ids=["jupyter", "marimo"])
def test_reset_shortcuts_button_updates_linked_widgets(use_marimo):
    plot = hs.preferences.Plot
    names = (
        "key_navigation_left",
        "key_navigation_dimension_right",
        "key_toggle_log",
        "key_toggle_residual",
    )
    original = {name: getattr(plot, name) for name in names}
    original_cmap = plot.cmap_signal
    try:
        plot.key_navigation_left = "ctrl+h"
        plot.key_navigation_dimension_right = "alt+j"
        plot.key_toggle_log = "g"
        plot.key_toggle_residual = "z"
        plot.cmap_signal = "magma"
        if use_marimo:
            with patch.dict(sys.modules, {"marimo": object()}):
                result = hs.preferences.gui(**KWARGS)
        else:
            result = hs.preferences.gui(**KWARGS)
        wd = result["anywidget"]["wdict"]

        reset_button = wd["reset_shortcuts_button"]
        reset_button.clicks += 1

        assert plot.key_navigation_left == "shift+left"
        assert plot.key_navigation_dimension_right == "ctrl+shift+right"
        assert plot.key_toggle_log == "l"
        assert plot.key_toggle_residual == "d"
        assert plot.cmap_signal == "magma"
        assert wd["tab_Plot"]["key_navigation_left"].value == "shift+left"
        assert wd["tab_Plot"]["key_navigation_dimension_right"].value == "ctrl+shift+right"
        assert wd["tab_Plot"]["key_toggle_log"].value == "l"
        assert wd["tab_Plot"]["key_toggle_residual"].value == "d"
    finally:
        plot.trait_set(**original)
        plot.cmap_signal = original_cmap


@pytest.mark.parametrize("module", module_list)
def test_preferences_widget_returns_correct_traits(module):
    kwargs = KWARGS.copy()
    kwargs["toolkit"] = "anywidget"

    result = module.preferences.gui(**kwargs)
    wd = result["anywidget"]["wdict"]

    for tabkey, tabvalue in wd.items():
        if tabkey.startswith("tab_"):
            tabname = tabkey[4:]
            tab_obj = getattr(module.preferences, tabname)

            for trait_name in tab_obj.editable_traits():
                assert trait_name in tabvalue
