/**
 * The table of the features of the extension: one row for each file of this folder. A feature is added by writing its
 * file and putting one row here. Read by `featureSet.ts`, which refuses two rows that take the same hand.
 */
import { askTab } from './askTab';
import { decorateFiles } from './decorateFiles';
import type { FeatureFactory } from './feature';
import { markLines } from './markLines';
import { notifyOperator } from './notifyOperator';
import { openLines } from './openLines';
import { pickOptions } from './pickOptions';
import { talkerStatus } from './talkerStatus';
import { tourSteps } from './tourSteps';

/** The name of the feature → how it is made. The name is for the log; the hands a feature takes are its own. */
export const FEATURES: Readonly<Record<string, FeatureFactory>> = {
  openLines,
  markLines,
  decorateFiles,
  tourSteps,
  notifyOperator,
  pickOptions,
  askTab,
  talkerStatus,
};
