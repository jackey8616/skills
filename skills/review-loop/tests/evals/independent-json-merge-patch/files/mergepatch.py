def merge_patch(document, patch):
    """Existing shallow object overlay; nested merges are not implemented."""
    if not isinstance(document, dict) or not isinstance(patch, dict):
        raise NotImplementedError('only object overlays are implemented')
    return dict(document, **patch)
