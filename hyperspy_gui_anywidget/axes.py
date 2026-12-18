"""Axis and navigation slider widgets for HyperSpy using anywidget."""

import weakref

from link_traits import link

from hyperspy_gui_anywidget.custom_widgets import (
    BoundedFloatTextWidget,
    CheckboxWidget,
    ContainerWidget,
    FloatTextWidget,
    IntSliderWidget,
    IntTextWidget,
    LabelWidget,
    TextWidget,
)
from hyperspy_gui_anywidget.utils import add_display_arg


def _supports_navigation_dimensions(axes_manager):
    return (
        axes_manager is not None
        and hasattr(axes_manager, "navigation_dimensions")
        and "navigation_dimensions_changed" in dir(axes_manager.events)
    )


def _disconnect_navigation_dimensions_event(axes_manager, callback):
    event = axes_manager.events.navigation_dimensions_changed
    if callback in event.connected:
        event.disconnect(callback)


class _NavigationDimensionControls:
    """Checkbox controls linked to ``AxesManager.navigation_dimensions``."""

    def __init__(self, axes_manager, axes):
        self.axes_manager = axes_manager
        self.supported = _supports_navigation_dimensions(axes_manager) and bool(axes)
        self.checkboxes = []
        self._syncing = False
        if not self.supported:
            return
        for index in range(len(axes)):
            checkbox = CheckboxWidget(
                value=False,
                description="",
                disabled=False,
                tooltip=(
                    "Use this navigation axis for arrow-key navigation. "
                    "Select up to two axes: the lower axis controls ←/→ "
                    "and the higher controls ↑/↓."
                ),
            )
            checkbox.observe(self._make_observer(index), names="value")
            self.checkboxes.append(checkbox)
        state_ref = weakref.ref(self)

        def _on_navigation_dimensions_changed():
            state = state_ref()
            if state is not None:
                state.sync()

        self._event_callback = _on_navigation_dimensions_changed
        axes_manager.events.navigation_dimensions_changed.connect(self._event_callback, [])
        self._event_callback_ref = weakref.finalize(
            self.checkboxes[0],
            _disconnect_navigation_dimensions_event,
            axes_manager,
            self._event_callback,
        )
        self.sync()

    def _make_observer(self, index):
        def observer(change):
            if self._syncing:
                return
            self._update_selection(index, change["new"])

        return observer

    def _set_checked(self, index, value):
        previous = self._syncing
        self._syncing = True
        try:
            self.checkboxes[index].value = value
        finally:
            self._syncing = previous

    def _update_selection(self, index, selected):
        dimensions = list(self.axes_manager.navigation_dimensions)
        if selected:
            if index in dimensions:
                return
            if len(dimensions) >= 2:
                self._set_checked(index, False)
                return
            dimensions.append(index)
            dimensions.sort()
        else:
            if index not in dimensions:
                return
            if len(dimensions) <= 1:
                self._set_checked(index, True)
                return
            dimensions.remove(index)
        self.axes_manager.navigation_dimensions = tuple(dimensions)
        self.sync()

    def sync(self):
        if not self.supported or self._syncing:
            return
        dimensions = self.axes_manager.navigation_dimensions
        self._syncing = True
        try:
            for index, checkbox in enumerate(self.checkboxes):
                selected = index in dimensions
                if checkbox.value != selected:
                    checkbox.value = selected
                if selected:
                    direction = "←/→" if index == dimensions[0] else "↑/↓"
                else:
                    direction = ""
                if checkbox.description != direction:
                    checkbox.description = direction
                disabled = (len(dimensions) == 2 and not selected) or (
                    len(dimensions) == 1 and selected
                )
                if checkbox.disabled != disabled:
                    checkbox.disabled = disabled
        finally:
            self._syncing = False

    def disconnect(self):
        if self.supported:
            _disconnect_navigation_dimensions_event(self.axes_manager, self._event_callback)
            self._event_callback_ref.detach()


@add_display_arg
def aw_navigation_sliders(obj, **kwargs):
    """Display navigation sliders for an AxesManager.

    Parameters
    ----------
    obj : hyperspy.axes.AxesManager
        Axes manager containing navigation axes.
    **kwargs
        Passed to ``get_aw_navigation_sliders``.

    Returns
    -------
    dict or None
        Result of ``get_aw_navigation_sliders`` with ``display`` handling.
    """
    return get_aw_navigation_sliders(obj, **kwargs)


def get_aw_navigation_sliders(obj, in_accordion=False, random_position_button=False, **kwargs):
    continuous_update = CheckboxWidget(value=True, description="Continuous update")
    wdict = {}
    wdict["continuous_update"] = continuous_update
    axes = list(obj)
    axes_manager = axes[0].axes_manager if axes else None
    navigation_controls = _NavigationDimensionControls(axes_manager, axes)
    widgets = []
    for i, axis in enumerate(obj):
        axis_dict = {}
        wdict["axis{}".format(i)] = axis_dict
        iwidget = IntSliderWidget(min=0, max=axis.size - 1, description="index")
        link((continuous_update, "value"), (iwidget, "continuous_update"))
        link((axis, "index"), (iwidget, "value"))
        if hasattr(axis, "scale"):
            vwidget = BoundedFloatTextWidget(
                min=axis.low_value, max=axis.high_value, step=axis.scale, description="value"
            )
        else:
            vwidget = BoundedFloatTextWidget(
                min=0, max=axis.size - 1, disabled=True, description="value"
            )
        link((continuous_update, "value"), (vwidget, "continuous_update"))
        link((axis, "value"), (vwidget, "value"))
        link((axis, "high_value"), (vwidget, "max"))
        link((axis, "low_value"), (vwidget, "min"))
        if hasattr(axis, "scale"):
            link((axis, "scale"), (vwidget, "step"))
        name = LabelWidget(value=str(axis.name))
        units = LabelWidget(value=str(axis.units) if axis.units else "")
        link((axis, "name"), (name, "value"))
        link((axis, "units"), (units, "value"))
        row = [name, iwidget, vwidget, units]
        if navigation_controls.supported:
            focus = navigation_controls.checkboxes[i]
            row.insert(0, focus)
            axis_dict["arrow_focus"] = focus
        bothw = ContainerWidget(children=row, layout="horizontal")
        widgets.append(bothw)
        axis_dict["value"] = vwidget
        axis_dict["index"] = iwidget
        axis_dict["units"] = units

    widgets.append(continuous_update)
    box = ContainerWidget(children=widgets, layout="vertical")
    return {"widget": box, "wdict": wdict}


@add_display_arg
def _get_axis_widgets(obj, arrow_focus=None):
    """Build widgets for a single DataAxis.

    Parameters
    ----------
    obj : hyperspy.axes.DataAxis
        The axis to build widgets for.

    Returns
    -------
    dict or None
        ``{"widget": ContainerWidget, "wdict": {...}}`` when
        ``display=False``, otherwise ``None`` (widget displayed inline).
    """
    widgets = []
    wd = {}
    if arrow_focus is not None:
        widgets.append(arrow_focus)
        wd["arrow_focus"] = arrow_focus
    name = TextWidget(description="Name")
    widgets.append(name)
    link((obj, "name"), (name, "value"))
    wd["name"] = name

    size = IntTextWidget(description="Size", disabled=True)
    widgets.append(size)
    link((obj, "size"), (size, "value"))
    wd["size"] = size

    index_in_array = IntTextWidget(description="Index in array", disabled=True)
    widgets.append(index_in_array)
    link((obj, "index_in_array"), (index_in_array, "value"))
    wd["index_in_array"] = index_in_array
    if obj.navigate:
        index = IntSliderWidget(min=0, max=obj.size - 1, description="Index")
        widgets.append(index)
        link((obj, "index"), (index, "value"))
        wd["index"] = index

        value = FloatTextWidget(description="Value", disabled=True)
        wd["value"] = value
        widgets.append(value)
        link((obj, "value"), (value, "value"))

    units = TextWidget(description="Units")
    widgets.append(units)
    link((obj, "units"), (units, "value"))
    wd["units"] = units

    if hasattr(obj, "scale"):
        scale = FloatTextWidget(description="Scale")
        widgets.append(scale)
        link((obj, "scale"), (scale, "value"))
        wd["scale"] = scale

    if hasattr(obj, "offset"):
        offset = FloatTextWidget(description="Offset")
        widgets.append(offset)
        link((obj, "offset"), (offset, "value"))
        wd["offset"] = offset

    if "_expression" in obj.__dict__.keys():
        expression = TextWidget(description="Expression", disabled=True)
        widgets.append(expression)
        link((obj, "_expression"), (expression, "value"))
        wd["expression"] = expression
        for i in range(len(obj.parameters_list)):
            parameter = FloatTextWidget(description=obj.parameters_list[i])
            widgets.append(parameter)
            link((obj, obj.parameters_list[i]), (parameter, "value"))
            wd["parameter"] = parameter
        if hasattr(obj.x, "scale"):
            scale = FloatTextWidget(description="x scale")
            widgets.append(scale)
            link((obj.x, "scale"), (scale, "value"))
            wd["scale"] = scale
        if hasattr(obj.x, "offset"):
            offset = FloatTextWidget(description="x offset")
            widgets.append(offset)
            link((obj.x, "offset"), (offset, "value"))
            wd["offset"] = offset

    return {"widget": ContainerWidget(children=widgets, layout="vertical"), "wdict": wd}


@add_display_arg
def aw_axes_gui(obj, **kwargs):
    """Build a tabbed GUI for an AxesManager.

    Parameters
    ----------
    obj : hyperspy.axes.AxesManager
        Axes manager to build the GUI for.
    **kwargs
        Passed through to the widget builder.

    Returns
    -------
    dict or None
        ``{"widget": ContainerWidget, "wdict": {...}}`` when
        ``display=False``, otherwise ``None`` (widget displayed inline).
    """
    wdict = {}
    nav_widgets = []
    sig_widgets = []
    navigation_axes = list(obj.navigation_axes)
    navigation_controls = _NavigationDimensionControls(obj, navigation_axes)
    i = 0
    for axis in navigation_axes:
        arrow_focus = navigation_controls.checkboxes[i] if navigation_controls.supported else None
        wd = _get_axis_widgets(axis, display=False, arrow_focus=arrow_focus)
        nav_widgets.append(wd["widget"])
        wdict["axis{}".format(i)] = wd["wdict"]
        i += 1
    for j, axis in enumerate(obj.signal_axes):
        wd = _get_axis_widgets(axis, display=False)
        sig_widgets.append(wd["widget"])
        wdict["axis{}".format(i + j)] = wd["wdict"]

    nav_container = ContainerWidget(
        children=nav_widgets,
        layout="accordion",
        titles=[f"Axis {i}" for i in range(obj.navigation_dimension)],
    )
    sig_container = ContainerWidget(
        children=sig_widgets,
        layout="accordion",
        titles=[f"Axis {j + obj.navigation_dimension + 1}" for j in range(obj.signal_dimension)],
    )
    tabs = ContainerWidget(children=[nav_container, sig_container], layout="horizontal")
    return {
        "widget": tabs,
        "wdict": wdict,
    }
