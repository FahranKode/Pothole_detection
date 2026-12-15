# Modified from ByteTrack (https://github.com)
# Copyright (c) 2021 Yifu Zhang
# Licensed under the MIT License

import numpy as np
import scipy.linalg

chi2inv95 = {
    1: 3.8415,
    2: 5.9915,
    3: 7.8147,
    4: 9.4877,
    5: 11.070,
    6: 12.592,
    7: 14.067,
    8: 15.507,
    9: 16.919
}


class kalmanfilter:
    def __init__(self, wpos, wvel):
        ndim, dt = 4, 1
        self.F = np.eye(2 * ndim, 2 * ndim, dtype=float)
        for i in range(ndim):
            self.F[i, ndim + i] = dt
        self.H = np.eye(ndim, 2 * ndim)
        self.weight_position = 1.0 / wpos
        self.weight_vel = 1.0 / wvel

    def initiate(self, measurement):
        position = np.asarray(measurement, dtype=float)
        vel = np.zeros_like(position)
        mean = np.r_[position, vel]
        std = [
            2 * self.weight_position * position[3],
            2 * self.weight_position * position[3],
            1e-2,
            2 * self.weight_position * measurement[3],
            10 * self.weight_vel * measurement[3],
            10 * self.weight_vel * measurement[3],
            1e-5,
            10 * self.weight_vel * measurement[3]
        ]
        covarians = np.diag(np.square(std))
        return mean, covarians

    def pred(self, mean, covarians):
        new_mean = self.F @ mean
        std = [
            self.weight_position * mean[3],
            self.weight_position * mean[3],
            1e-2,
            self.weight_position * mean[3],
            self.weight_vel * mean[3],
            self.weight_vel * mean[3],
            1e-5,
            self.weight_vel * mean[3]
        ]
        Q = np.diag(np.square(std))
        new_covarians = self.F @ covarians @ self.F.T + Q
        return new_mean, new_covarians

    def project(self, new_mean, new_covarians):
        projected_mean = self.H @ new_mean
        std = [
            self.weight_position * new_mean[3],
            self.weight_position * new_mean[3],
            1e-1,
            self.weight_position * new_mean[3]
        ]
        noise_sensor = np.diag(np.square(std))
        projected_covarians = (self.H @ new_covarians @ self.H.T) + noise_sensor
        return projected_mean, projected_covarians

    def update(self, pred_mean, pred_covarians, measurement):
        z, s = self.project(pred_mean, pred_covarians)
        kalman_gain = pred_covarians @ self.H.T @ np.linalg.inv(s)
        error = measurement - z
        final_mean = pred_mean + (kalman_gain @ error)
        final_covarians = (np.eye(8, 8) - (kalman_gain @ self.H)) @ pred_covarians
        return final_mean, final_covarians