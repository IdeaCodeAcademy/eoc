# Trace competing inherited views

Use when two or more inherited views insert, move, replace, or modify the
same named anchor. Start with the failing external ID, visible fields, and
the target addon's install order.

1. List each inherited view's owner, parent, priority, selector, and position.
   Match the selector inside its own parent source and retain unmatched or
   duplicate nodes as specific findings.
2. Identify which installed view can remove or relocate the anchor. For a
   repeated field name, add a stable ancestor or another verified semantic
   condition. Check the intended view mode and role as well as the XML ID.
3. Observe the composed view with relevant sibling addons and roles on the
   authorized target. Test the proposed anchor and the contrasting role or
   module combination. Record runtime composition as unverified when the
   target cannot render the view.

See [XML view rules](../../../rules/frontend/xml-views.md) and
[view, action and menu evidence](../../../knowledge/frontend/xml/views-actions-menus.md).
