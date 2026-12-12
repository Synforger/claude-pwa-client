/**
 * The table of the features of the extension: one row for each file of this folder. A feature is added by writing its
 * file and putting one row here. Read by `featureSet.ts`, which refuses two rows that take the same hand.
 */
import type { FeatureFactory } from './feature';
import { markLines } from './markLines';
import { openLines } from './openLines';
import { breakpointList } from './breakpointList';
import { debugState } from './debugState';
import { runTask } from './runTask';
import { taskList } from './taskList';
import { openUrl } from './openUrl';
import { reviewScm } from './reviewScm';
import { timelineRows } from './timelineRows';
import { findFiles } from './findFiles';
import { notebookCells } from './notebookCells';

/** The name of the feature → how it is made. The name is for the log; the hands a feature takes are its own. */
export const FEATURES: Readonly<Record<string, FeatureFactory>> = {
  openLines,
  markLines,
  breakpointList,
  debugState,
  taskList,
  runTask,
  openUrl,
  reviewScm,
  timelineRows,
  findFiles,
  notebookCells,
};
