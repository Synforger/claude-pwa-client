/**
 * The table of the features of the extension: one row for each file of this folder. A feature is added by writing its
 * file and putting one row here. Read by `featureSet.ts`, which refuses two rows that take the same hand.
 */
import { diffProposal } from './diffProposal';
import type { FeatureFactory } from './feature';
import { languageQueries } from './languageQueries';
import { markLines } from './markLines';
import { noteLines } from './noteLines';
import { openLines } from './openLines';
import { reviewMarks } from './reviewMarks';

/** The name of the feature → how it is made. The name is for the log; the hands a feature takes are its own. */
export const FEATURES: Readonly<Record<string, FeatureFactory>> = {
  openLines,
  markLines,
  diffProposal,
  reviewMarks,
  languageQueries,
  noteLines,
};
