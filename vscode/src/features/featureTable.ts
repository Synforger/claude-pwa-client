/**
 * The table of the features of the extension: one row for each file of this folder. A feature is added by writing its
 * file and putting one row here. Read by `featureSet.ts`, which refuses two rows that take the same hand.
 */
import { askTab } from './askTab';
import { breakpointList } from './breakpointList';
import { debugState } from './debugState';
import { decorateFiles } from './decorateFiles';
import { diffProposal } from './diffProposal';
import type { FeatureFactory } from './feature';
import { findFiles } from './findFiles';
import { languageQueries } from './languageQueries';
import { markLines } from './markLines';
import { notebookCells } from './notebookCells';
import { noteLines } from './noteLines';
import { notifyOperator } from './notifyOperator';
import { openLines } from './openLines';
import { openUrl } from './openUrl';
import { pickOptions } from './pickOptions';
import { reviewMarks } from './reviewMarks';
import { reviewScm } from './reviewScm';
import { runTask } from './runTask';
import { talkerStatus } from './talkerStatus';
import { taskList } from './taskList';
import { timelineRows } from './timelineRows';
import { tourSteps } from './tourSteps';

/** The name of the feature → how it is made. The name is for the log; the hands a feature takes are its own. */
export const FEATURES: Readonly<Record<string, FeatureFactory>> = {
  openLines,
  markLines,
  diffProposal,
  reviewMarks,
  languageQueries,
  noteLines,
  decorateFiles,
  tourSteps,
  notifyOperator,
  pickOptions,
  askTab,
  talkerStatus,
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
