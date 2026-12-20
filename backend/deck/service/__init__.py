"""The mouths other code calls: make, change, move, reorder, link, label, read. Each write takes the writer, judges with
`rules/`, writes through `store/` and adds its lines to the record, all in one transaction. A refused write raises
`Refused` and writes nothing."""
