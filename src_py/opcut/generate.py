import io
import typing

import cairo

from opcut import common


def generate(result: common.Result,
             output_format: common.OutputFormat,
             panel_id: typing.Optional[str] = None,
             settings: common.OutputSettings = common.OutputSettings()
             ) -> bytes:
    """Generate output"""
    ret = io.BytesIO()

    if output_format == common.OutputFormat.PDF:
        surface_cls = cairo.PDFSurface

    elif output_format == common.OutputFormat.SVG:
        surface_cls = cairo.SVGSurface

    else:
        raise ValueError('unsupported output type')

    with surface_cls(ret,
                     settings.pagesize[0],
                     settings.pagesize[1]) as surface:
        for panel in result.params.panels:
            if panel_id and panel.id != panel_id:
                continue

            # Skip panels with no used items
            has_used_items = any(used.panel == panel for used in result.used)
            if not has_used_items:
                continue

            _write_panel(surface, settings, result, panel)
            surface.show_page()

    return ret.getvalue()


def _write_panel(surface, settings, result, panel):
    scale = _calculate_scale(settings, panel)
    width = panel.width * scale
    height = panel.height * scale
    x0 = ((settings.pagesize[0] - width) * settings.margin_left /
          (settings.margin_left + settings.margin_right))
    y0 = ((settings.pagesize[1] - height) * settings.margin_top /
          (settings.margin_top + settings.margin_bottom))

    ctx = cairo.Context(surface)
    ctx.set_line_width(0)
    ctx.set_source_rgb(0.5, 0.5, 0.5)
    ctx.rectangle(x0, y0, width, height)
    ctx.fill()

    for used in result.used:
        if used.panel != panel:
            continue
        _write_used(surface, settings, scale, x0, y0, used)

    for unused in result.unused:
        if unused.panel != panel:
            continue
        _write_unused(surface, scale, x0, y0, unused)

    # Draw panel dimensions (stock dimensions) outside the box
    if settings.show_dimensions:
        dimension_font_size = settings.font_size * 0.8
        padding = dimension_font_size * 1.5
        
        # Width dimension (below the panel)
        _write_centered_text(surface, x0 + width / 2, y0 + height + padding,
                             str(panel.width), dimension_font_size)
        
        # Height dimension (left side, rotated)
        ctx = cairo.Context(surface)
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_font_size(dimension_font_size)
        ctx.save()
        ctx.translate(x0 - padding, y0 + height / 2)
        ctx.rotate(-1.5708)  # -90 degrees in radians
        text_ext = ctx.text_extents(str(panel.height))
        ctx.move_to(-text_ext.width / 2, text_ext.height / 2)
        ctx.show_text(str(panel.height))
        ctx.restore()

    _write_centered_text(surface, settings.pagesize[0] / 2,
                         settings.pagesize[1] - settings.margin_bottom / 2,
                         panel.id, settings.font_size)


def _write_used(surface, settings, scale, x0, y0, used):
    width = used.item.width * scale
    height = used.item.height * scale
    if used.rotate:
        width, height = height, width
    x = x0 + used.x * scale
    y = y0 + used.y * scale

    ctx = cairo.Context(surface)
    ctx.set_line_width(0)
    ctx.set_source_rgb(0.9, 0.9, 0.9)
    ctx.rectangle(x, y, width, height)
    ctx.fill()

    # Draw item name - rotate parallel to longest dimension, position at 1/3 height and 2/3 width
    item_width = used.item.height if used.rotate else used.item.width
    item_height = used.item.width if used.rotate else used.item.height
    name_text = used.item.id + (' (r)' if used.rotate else '')
    
    if width >= height:
        # Horizontal orientation - name parallel to width, at 2/3 width and 1/3 height
        _write_centered_text(surface, x + width * 2 / 3, y + height / 3,
                             name_text, settings.font_size)
    else:
        # Vertical orientation - name rotated parallel to height, at 1/3 width and 2/3 height
        ctx = cairo.Context(surface)
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_font_size(settings.font_size)
        ctx.save()
        ctx.translate(x + width / 3, y + height * 2 / 3)
        ctx.rotate(-1.5708)  # -90 degrees in radians
        text_ext = ctx.text_extents(name_text)
        ctx.move_to(-text_ext.width / 2, text_ext.height / 2)
        ctx.show_text(name_text)
        ctx.restore()
    
    # Draw dimensions with padding (only if show_dimensions is enabled)
    if settings.show_dimensions:
        dimension_font_size = settings.font_size * 0.8
        padding = dimension_font_size * 0.8
        
        # Width dimension (bottom, with padding from edge)
        _write_centered_text(surface, x + width / 2, y + height - padding,
                             str(item_width), dimension_font_size)
        
        # Height dimension (right side, rotated, with padding from edge)
        ctx = cairo.Context(surface)
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_font_size(dimension_font_size)
        ctx.save()
        ctx.translate(x + width - padding, y + height / 2)
        ctx.rotate(-1.5708)  # -90 degrees in radians
        text_ext = ctx.text_extents(str(item_height))
        ctx.move_to(-text_ext.width / 2, text_ext.height / 2)
        ctx.show_text(str(item_height))
        ctx.restore()


def _write_unused(surface, scale, x0, y0, unused):
    width = unused.width * scale
    height = unused.height * scale
    x = x0 + unused.x * scale
    y = y0 + unused.y * scale

    ctx = cairo.Context(surface)
    ctx.set_line_width(0)
    ctx.set_source_rgb(0.7, 0.7, 0.7)
    ctx.rectangle(x, y, width, height)
    ctx.fill()


def _write_centered_text(surface, x, y, text, font_size=12.0):
    ctx = cairo.Context(surface)
    ctx.set_source_rgb(0, 0, 0)
    ctx.set_font_size(font_size)
    text_ext = ctx.text_extents(text)
    ctx.move_to(x - text_ext.width / 2,
                y + text_ext.height / 2)
    ctx.show_text(text)


def _calculate_scale(settings, panel):
    page_width = (settings.pagesize[0] - settings.margin_left -
                  settings.margin_right)
    page_height = (settings.pagesize[1] - settings.margin_top -
                   settings.margin_bottom)
    page_ratio = page_width / page_height
    panel_ratio = panel.width / panel.height
    return (page_width / panel.width if panel_ratio > page_ratio
            else page_height / panel.height)
