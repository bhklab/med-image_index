# Legacy notebooks

These are the per-collection notebooks used to add a NIfTI dataset before `collections/<Name>/collection.yaml` existed. Each one downloaded the collection and crawled the files on disk. That flow is superseded by `pixi run index-nifti`, which builds the index from the source's remote file listing. They stay here until every NIfTI collection has a config. They reference APIs and paths that no longer exist and are not expected to run.
